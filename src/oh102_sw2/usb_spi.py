"""Guarded WinUSB SPI flash transport for Baseus BS-OH102 (VL822 06D4 -> Puya P25Q40H).

WARNING — USE AT YOUR OWN RISK:
  Flashing SPI NOR flash on a live USB-C hub carries an inherent risk of permanently
  bricking the device if power is lost, USB communication drops, or the unit uses a
  different hardware/firmware revision. This transport was physically validated across
  7 full dual-bank flash cycles on the author's own Baseus BS-OH102 (VL822 06D4 +
  VL103 138.81.2.38 + Puya P25Q40H), but NO WARRANTY OR GUARANTEE is provided for
  any other unit.
"""
from __future__ import annotations

import ctypes as c
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Sequence, Tuple

from . import __version__

from .constants import (
    EXPECTED_JEDEC_P25Q40H,
    GUARDED_WRITE_HI,
    GUARDED_WRITE_LO,
    SPI_FLASH_SIZE,
    SPI_PAGE_CHUNK,
    SPI_SECTOR_SIZE,
    STOCK_VL103_CRC16_USB,
    STOCK_VL103_SHA256,
    V7_SF_HPD2_SHA256,
    VL103_FW1_END,
    VL103_FW1_START,
    VL103_FW2_END,
    VL103_FW2_START,
    VL103_IMAGE_SIZE,
    VL822_REGION_END,
)
from .crc import sha256_hex, verify_vl103_crc
from .patcher import build_v7_sf_hpd2


class SafetyViolationError(RuntimeError):
    """Raised whenever a hard hardware/address/integrity safety lock blocks an operation."""


def assert_erase_address_allowed(addr: int) -> None:
    if addr % SPI_SECTOR_SIZE != 0 or not (GUARDED_WRITE_LO <= addr <= GUARDED_WRITE_HI - SPI_SECTOR_SIZE):
        raise SafetyViolationError(
            f"HARD SAFETY LOCK: Refused 4 KiB sector erase at 0x{addr:06X} "
            f"(allowed range: [0x{GUARDED_WRITE_LO:06X}, 0x{GUARDED_WRITE_HI:06X}))"
        )


def assert_program_address_allowed(addr: int, length: int) -> None:
    if (
        length != SPI_PAGE_CHUNK
        or addr % SPI_PAGE_CHUNK != 0
        or not (GUARDED_WRITE_LO <= addr <= GUARDED_WRITE_HI - SPI_PAGE_CHUNK)
    ):
        raise SafetyViolationError(
            f"HARD SAFETY LOCK: Refused {length}-byte program at 0x{addr:06X} "
            f"(allowed range: [0x{GUARDED_WRITE_LO:06X}, 0x{GUARDED_WRITE_HI:06X}))"
        )


class SpiTransport(Protocol):
    def read_jedec(self) -> bytes: ...
    def read_sr1(self) -> int: ...
    def read_sr2(self) -> int: ...
    def read_range(self, start: int, length: int) -> bytes: ...
    def erase_4k_guarded(self, addr: int) -> Tuple[int, float]: ...
    def program_64_guarded(self, addr: int, data: bytes) -> Tuple[int, float]: ...


@dataclass(frozen=True)
class DiscoveredDevice:
    device_path: str
    service: str
    parent_verified_rev_06d4: bool


def discover_billboard_device() -> DiscoveredDevice:
    """Discover the Baseus BS-OH102 internal VIA Billboard (`2109:8818`) on Windows."""
    if sys.platform != "win32":
        raise RuntimeError(
            "Direct WinUSB SPI access requires Windows. "
            "All offline commands (`inspect`, `verify`, `build`) work on Linux, macOS, and Windows."
        )

    ps_cmd = r"""
    $ErrorActionPreference = 'Stop'
    $devs = Get-PnpDevice -PresentOnly -Status OK | Where-Object { $_.InstanceId -match '^USB\\VID_2109&PID_8818\\' }
    if (-not $devs) { throw 'No active USB\VID_2109&PID_8818 device found.' }
    $b = @($devs)[0]
    $parentId = ($b | Get-PnpDeviceProperty -KeyName 'DEVPKEY_Device_Parent').Data
    $svc = ($b | Get-PnpDeviceProperty -KeyName 'DEVPKEY_Device_Service').Data
    $parent = Get-PnpDevice -PresentOnly -InstanceId $parentId
    $parentHwIds = @($parent | Get-PnpDeviceProperty -KeyName 'DEVPKEY_Device_HardwareIds').Data
    [pscustomobject]@{
        instance_id = $b.InstanceId
        service = $svc
        parent_hwids = $parentHwIds
    } | ConvertTo-Json -Compress
    """
    raw = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        timeout=20,
    ).decode("utf-8")
    info = json.loads(raw)
    if str(info["service"]).upper() != "WINUSB":
        raise SafetyViolationError(
            f"Expected WINUSB service on 2109:8818, got {info['service']!r}"
        )
    hwids = [str(s).upper() for s in info["parent_hwids"]]
    if not any("VID_2109&PID_2822&REV_06D4" in s for s in hwids):
        raise SafetyViolationError(
            f"Parent USB hub is NOT VIA VL822 REV_06D4 (found: {hwids}). Refusing access."
        )
    dev_path = (
        "\\\\?\\"
        + info["instance_id"].replace("\\", "#")
        + "#{a5dcbf10-6530-11d2-901f-00c04fb951ed}"
    )
    return DiscoveredDevice(
        device_path=dev_path,
        service=str(info["service"]),
        parent_verified_rev_06d4=True,
    )


class _UsbSetupPacket(c.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("bmRequestType", c.c_uint8),
        ("bRequest", c.c_uint8),
        ("wValue", c.c_uint16),
        ("wIndex", c.c_uint16),
        ("wLength", c.c_uint16),
    ]


class GuardedWinUsbSpi:
    """Native Windows `winusb.dll` transport over VIA Billboard `2109:8818`."""

    def __init__(self, device_path: str):
        if sys.platform != "win32":
            raise RuntimeError("GuardedWinUsbSpi requires Windows (winusb.dll)")
        from ctypes import wintypes as w

        self._w = w
        self.device_path = device_path
        self.k = c.WinDLL("kernel32.dll", use_last_error=True)
        self.usb = c.WinDLL("winusb.dll", use_last_error=True)
        self.k.CreateFileW.argtypes = [
            w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE
        ]
        self.k.CreateFileW.restype = w.HANDLE
        self.k.CloseHandle.argtypes = [w.HANDLE]
        self.usb.WinUsb_Initialize.argtypes = [w.HANDLE, c.POINTER(w.HANDLE)]
        self.usb.WinUsb_Initialize.restype = w.BOOL
        self.usb.WinUsb_QueryInterfaceSettings.argtypes = [w.HANDLE, c.c_ubyte, w.LPVOID]
        self.usb.WinUsb_QueryInterfaceSettings.restype = w.BOOL
        self.usb.WinUsb_ControlTransfer.argtypes = [
            w.HANDLE, _UsbSetupPacket, w.LPVOID, w.ULONG, c.POINTER(w.ULONG), w.LPVOID
        ]
        self.usb.WinUsb_ControlTransfer.restype = w.BOOL
        self.usb.WinUsb_Free.argtypes = [w.HANDLE]
        self.h = None
        self.u = None

    def __enter__(self) -> "GuardedWinUsbSpi":
        w = self._w
        h = self.k.CreateFileW(self.device_path, 0xC0000000, 3, None, 3, 0x40000000, None)
        if h == c.c_void_p(-1).value:
            raise OSError(f"CreateFileW failed: {c.WinError(c.get_last_error())}")
        self.h = h
        u = w.HANDLE()
        if not self.usb.WinUsb_Initialize(h, c.byref(u)):
            self.k.CloseHandle(h)
            self.h = None
            raise OSError(f"WinUsb_Initialize failed: {c.WinError(c.get_last_error())}")
        self.u = u
        try:
            desc = (c.c_ubyte * 9)()
            if not self.usb.WinUsb_QueryInterfaceSettings(u, 0, desc):
                raise OSError(f"WinUsb_QueryInterfaceSettings failed: {c.WinError(c.get_last_error())}")
            if bytes(desc[:6]) != bytes.fromhex("090400000011"):
                raise SafetyViolationError(
                    f"Unexpected USB interface descriptor: {bytes(desc).hex()} (expected Billboard class 0x11)"
                )
        except BaseException:
            # __exit__ is not invoked by with when __enter__ fails.
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.u is not None:
            self.usb.WinUsb_Free(self.u)
            self.u = None
        if self.h is not None:
            self.k.CloseHandle(self.h)
            self.h = None

    def _ctrl_in(self, raw_setup: bytes, length: int) -> bytes:
        assert len(raw_setup) == 8 and raw_setup[0] == 0xC0
        buf = (c.c_ubyte * length)()
        actual = self._w.ULONG()
        ok = self.usb.WinUsb_ControlTransfer(
            self.u, _UsbSetupPacket.from_buffer_copy(raw_setup), buf, length, c.byref(actual), None
        )
        if not ok:
            raise OSError(f"WinUsb_ControlTransfer IN failed: {c.WinError(c.get_last_error())}")
        if actual.value != length:
            raise RuntimeError(f"Short USB IN transfer: {actual.value}/{length}")
        return bytes(buf)

    def _ctrl_out(self, raw_setup: bytes, payload: bytes = b"") -> None:
        assert len(raw_setup) == 8 and raw_setup[0] == 0x40
        n = len(payload)
        buf = (c.c_ubyte * n)(*payload) if n > 0 else None
        actual = self._w.ULONG()
        ok = self.usb.WinUsb_ControlTransfer(
            self.u, _UsbSetupPacket.from_buffer_copy(raw_setup), buf, n, c.byref(actual), None
        )
        if not ok:
            raise OSError(f"WinUsb_ControlTransfer OUT failed: {c.WinError(c.get_last_error())}")
        if actual.value != n:
            raise RuntimeError(f"Short USB OUT transfer: {actual.value}/{n}")

    def read_jedec(self) -> bytes:
        return self._ctrl_in(bytes.fromhex("c0c19f0000000400"), 4)

    def read_sr1(self) -> int:
        return self._ctrl_in(bytes.fromhex("c0c1050000000100"), 1)[0]

    def read_sr2(self) -> int:
        return self._ctrl_in(bytes.fromhex("c0c1350000000100"), 1)[0]

    def read_64(self, addr: int) -> bytes:
        if not (0 <= addr <= SPI_FLASH_SIZE - SPI_PAGE_CHUNK and addr % SPI_PAGE_CHUNK == 0):
            raise ValueError(f"Invalid read_64 address: 0x{addr:06X}")
        setup = bytes([0xC0, 0xC4, 0x03]) + addr.to_bytes(3, "big") + struct.pack("<H", SPI_PAGE_CHUNK)
        return self._ctrl_in(setup, SPI_PAGE_CHUNK)

    def read_range(self, start: int, length: int) -> bytes:
        if start % SPI_PAGE_CHUNK != 0 or length % SPI_PAGE_CHUNK != 0:
            raise ValueError("start and length must be 64-byte aligned")
        if start < 0 or length < 0 or start + length > SPI_FLASH_SIZE:
            raise ValueError("Read outside SPI flash")
        return b"".join(self.read_64(a) for a in range(start, start + length, SPI_PAGE_CHUNK))

    def _wren_and_check(self) -> None:
        self._ctrl_out(bytes.fromhex("40c1060000000000"))
        sr1 = self.read_sr1()
        if (sr1 & 0x03) != 0x02:
            raise RuntimeError(f"SPI WREN failed to latch WEL=1 cleanly (SR1=0x{sr1:02X})")

    def _wait_wip(self, timeout_s: float = 2.0) -> Tuple[int, float]:
        t0 = time.perf_counter()
        polls = 0
        while True:
            sr1 = self.read_sr1()
            polls += 1
            if (sr1 & 0x01) == 0:
                return polls, (time.perf_counter() - t0) * 1000.0
            if (time.perf_counter() - t0) > timeout_s:
                raise RuntimeError(f"SPI WIP timeout after {timeout_s}s (SR1=0x{sr1:02X})")
            time.sleep(0.001)

    def erase_4k_guarded(self, addr: int) -> Tuple[int, float]:
        assert_erase_address_allowed(addr)
        self._wren_and_check()
        setup = bytes([0x40, 0xC4, 0x20]) + addr.to_bytes(3, "big") + struct.pack("<H", 0)
        self._ctrl_out(setup)
        return self._wait_wip(timeout_s=2.0)

    def program_64_guarded(self, addr: int, data: bytes) -> Tuple[int, float]:
        assert_program_address_allowed(addr, len(data))
        if data == b"\xff" * SPI_PAGE_CHUNK:
            return 0, 0.0
        self._wren_and_check()
        setup = bytes([0x40, 0xD4, 0x02]) + addr.to_bytes(3, "big") + struct.pack("<H", SPI_PAGE_CHUNK)
        self._ctrl_out(setup, data)
        return self._wait_wip(timeout_s=1.0)


def read_and_verify_double_dump(spi: SpiTransport) -> Tuple[bytes, Dict]:
    """Perform a full 512 KiB read-only SPI dump twice and require bit-for-bit equality."""
    t0 = time.perf_counter()
    jedec = spi.read_jedec()
    sr1 = spi.read_sr1()
    sr2 = spi.read_sr2()
    if jedec[:3] != EXPECTED_JEDEC_P25Q40H:
        raise SafetyViolationError(
            f"Unexpected SPI JEDEC ID {jedec.hex()} (expected Puya P25Q40H 856013)"
        )
    pass1 = spi.read_range(0, SPI_FLASH_SIZE)
    pass2 = spi.read_range(0, SPI_FLASH_SIZE)
    if len(pass1) != SPI_FLASH_SIZE or len(pass2) != SPI_FLASH_SIZE:
        raise SafetyViolationError("Incomplete SPI dump")
    if pass1 != pass2:
        raise SafetyViolationError(
            "Double-read verification FAILED: pass 1 and pass 2 differed. "
            "Disconnect hub for 10 s, reconnect solo to PC, and retry."
        )
    return pass1, {
        "size_bytes": len(pass1),
        "sha256": sha256_hex(pass1),
        "jedec_hex": jedec.hex(),
        "sr1": f"0x{sr1:02X}",
        "sr2": f"0x{sr2:02X}",
        "double_read_verified": True,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
    }


def write_vl103_bank_verified(
    spi: SpiTransport,
    base_addr: int,
    image32k: bytes,
    label: str,
) -> Dict:
    if base_addr not in (VL103_FW1_START, VL103_FW2_START) or len(image32k) != VL103_IMAGE_SIZE:
        raise SafetyViolationError(
            f"Invalid VL103 bank write request: base=0x{base_addr:06X}, len={len(image32k)}"
        )
    crc_ok, stored_crc, calc_crc = verify_vl103_crc(image32k)
    if not crc_ok:
        raise SafetyViolationError(
            f"Refusing to flash image with invalid CRC-16/USB: stored=0x{stored_crc:04X}, calc=0x{calc_crc:04X}"
        )

    t0 = time.perf_counter()
    sector_logs = []
    for s_idx in range(8):
        s_addr = base_addr + s_idx * SPI_SECTOR_SIZE
        expected_sector = image32k[s_idx * SPI_SECTOR_SIZE : (s_idx + 1) * SPI_SECTOR_SIZE]
        ok = False
        attempts = 0
        se_ms = 0.0
        pp_blocks = 0
        for attempt in range(1, 4):
            attempts = attempt
            _, se_ms = spi.erase_4k_guarded(s_addr)
            if spi.read_range(s_addr, SPI_SECTOR_SIZE) != b"\xff" * SPI_SECTOR_SIZE:
                continue
            pp_blocks = 0
            for off in range(0, SPI_SECTOR_SIZE, SPI_PAGE_CHUNK):
                blk = expected_sector[off : off + SPI_PAGE_CHUNK]
                if blk != b"\xff" * SPI_PAGE_CHUNK:
                    spi.program_64_guarded(s_addr + off, blk)
                    pp_blocks += 1
            if spi.read_range(s_addr, SPI_SECTOR_SIZE) == expected_sector:
                ok = True
                break
        if not ok:
            raise RuntimeError(
                f"Sector verification failed for {label} at 0x{s_addr:06X} after {attempts} attempts"
            )
        sector_logs.append(
            {
                "sector": f"0x{s_addr:06X}",
                "attempts": attempts,
                "erase_ms": round(se_ms, 2),
                "programmed_64b_blocks": pp_blocks,
                "verified": True,
            }
        )

    rb_full = spi.read_range(base_addr, VL103_IMAGE_SIZE)
    if rb_full != image32k:
        raise RuntimeError(f"Full 32 KiB bank readback verification failed for {label}")

    return {
        "label": label,
        "base": f"0x{base_addr:06X}",
        "sha256": sha256_hex(rb_full),
        "crc16_usb": f"0x{stored_crc:04X}",
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "sectors": sector_logs,
    }


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format with trailing Z."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _paths_refer_to_same_target(path_a: Path, path_b: Path) -> bool:
    """Return True if two paths refer to the same file, including symlinks and equivalent paths."""
    try:
        if path_a.exists() and path_b.exists() and os.path.samefile(path_a, path_b):
            return True
    except OSError:
        pass
    norm_a = os.path.normcase(os.path.realpath(str(path_a)))
    norm_b = os.path.normcase(os.path.realpath(str(path_b)))
    return norm_a == norm_b


def assert_log_path_safe(
    log_path: Optional[Path],
    protected_paths: Optional[Sequence[Optional[Path]]] = None,
) -> None:
    """Refuse any `--log` path that points to a directory or collides with protected input files."""
    if log_path is None:
        return
    if log_path.exists() and log_path.is_dir():
        raise SafetyViolationError(
            f"Refusing to use --log path '{log_path}': destination is an existing directory."
        )
    if protected_paths:
        for protected in protected_paths:
            if protected is None:
                continue
            if _paths_refer_to_same_target(log_path, protected):
                raise SafetyViolationError(
                    f"Refusing to overwrite protected input file '{protected}' with --log path '{log_path}'."
                )


def _format_exception(exc: BaseException) -> str:
    """Return a non-empty exception summary including the exception class name."""
    msg = str(exc).strip()
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


def _persist_report_atomic(log_path: Path, report: Dict) -> None:
    """Atomically write JSON report via same-directory temp file, flush, fsync, and os.replace."""
    if log_path.exists() and log_path.is_dir():
        raise IsADirectoryError(f"Log path is an existing directory: {log_path}")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{log_path.name}.",
        suffix=".tmp",
        dir=str(log_path.parent),
    )
    tmp_path = Path(tmp_name)
    replaced = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, log_path)
        replaced = True
        if os.name != "nt":
            try:
                dir_fd = os.open(str(log_path.parent), os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
    except (Exception, KeyboardInterrupt):
        if not replaced:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def _reconcile_persisted_checkpoint(
    log_path: Path,
    *,
    operation_id: str,
    prev_seq: int,
    prev_ts: Optional[str],
    candidate_seq: int,
    candidate_ts: str,
    prev_reserved_seq: int,
) -> Tuple[int, Optional[str], int, str]:
    """Inspect local destination JSON after an interrupted/failed atomic write to avoid sequence reuse.

    Returns `(confirmed_seq, confirmed_ts, reserved_seq, outcome)` where `outcome` is one of:
      - `"persisted"`: candidate checkpoint is verifiably on disk (advance both confirmed & reserved).
      - `"not_persisted"`: previous checkpoint (or absence when `prev_seq == 0`) is verifiably intact.
      - `"ambiguous"`: disk state cannot be proven; preserve `confirmed_seq` conservatively while
        reserving `candidate_seq` so the sequence number is never reused.
    """
    try:
        if not log_path.exists():
            if prev_seq == 0:
                return 0, None, prev_reserved_seq, "not_persisted"
            return prev_seq, prev_ts, max(prev_reserved_seq, candidate_seq), "ambiguous"
        disk = json.loads(log_path.read_text(encoding="utf-8"))
        if not isinstance(disk, dict):
            return prev_seq, prev_ts, max(prev_reserved_seq, candidate_seq), "ambiguous"
        if disk.get("operation_id") != operation_id:
            if prev_seq == 0:
                return 0, None, prev_reserved_seq, "not_persisted"
            return prev_seq, prev_ts, max(prev_reserved_seq, candidate_seq), "ambiguous"
        disk_seq = disk.get("checkpoint_sequence")
        disk_ts = disk.get("last_checkpoint_at_utc")
        if isinstance(disk_seq, int):
            if disk_seq >= candidate_seq and (disk_seq > candidate_seq or disk_ts == candidate_ts):
                return disk_seq, disk_ts, max(prev_reserved_seq, disk_seq), "persisted"
            if disk_seq == prev_seq and prev_seq > 0 and disk_ts == prev_ts:
                return prev_seq, prev_ts, prev_reserved_seq, "not_persisted"
            if disk_seq >= candidate_seq:
                return disk_seq, disk_ts, max(prev_reserved_seq, disk_seq), "persisted"
        return prev_seq, prev_ts, max(prev_reserved_seq, candidate_seq), "ambiguous"
    except (Exception, KeyboardInterrupt):
        return prev_seq, prev_ts, max(prev_reserved_seq, candidate_seq), "ambiguous"


def _persist_report_safely(
    log_path: Optional[Path],
    report: Dict,
    *,
    stage: Optional[str] = None,
    suppress_interrupt: bool = False,
    reserved_seq_box: Optional[List[int]] = None,
) -> bool:
    """Atomically persist JSON report with monotonic sequence reconciliation.

    - Ordinary exceptions (e.g. OSError) are recorded in `logging_errors` and never mask
      an in-flight error or block emergency rollback.
    - KeyboardInterrupt is re-raised during active-operation checkpoints (`suppress_interrupt=False`)
      so voluntary cancellation halts safely before starting another destructive stage.
    - During error/interrupt teardown (`suppress_interrupt=True`), a secondary KeyboardInterrupt
      is recorded without masking the primary exception or entering recursive persistence.
    - After any failure or interrupt, the local JSON file is reconciled so a `checkpoint_sequence`
      that was already promoted by `os.replace()` (or is ambiguous) is never reused.
    """
    if log_path is None:
        return True
    prev_seq = int(report.get("checkpoint_sequence", 0) or 0)
    prev_ts = report.get("last_checkpoint_at_utc")
    prev_reserved = reserved_seq_box[0] if reserved_seq_box is not None else prev_seq
    candidate_seq = max(prev_seq, prev_reserved) + 1
    now = _utc_now_iso()
    report["checkpoint_sequence"] = candidate_seq
    report["last_checkpoint_at_utc"] = now
    report["updated_at_utc"] = now
    try:
        _persist_report_atomic(log_path, report)
        if reserved_seq_box is not None:
            reserved_seq_box[0] = max(reserved_seq_box[0], candidate_seq)
        return True
    except KeyboardInterrupt as kbd_exc:
        conf_seq, conf_ts, new_reserved, _outcome = _reconcile_persisted_checkpoint(
            log_path,
            operation_id=str(report.get("operation_id") or ""),
            prev_seq=prev_seq,
            prev_ts=prev_ts,
            candidate_seq=candidate_seq,
            candidate_ts=now,
            prev_reserved_seq=prev_reserved,
        )
        report["checkpoint_sequence"] = conf_seq
        report["last_checkpoint_at_utc"] = conf_ts
        if reserved_seq_box is not None:
            reserved_seq_box[0] = new_reserved
        errs = report.setdefault("logging_errors", [])
        errs.append(
            {
                "stage": stage or report.get("active_stage") or "finalize",
                "timestamp_utc": now,
                "error": _format_exception(kbd_exc),
            }
        )
        if suppress_interrupt:
            print(
                f"WARNING: Interrupted while persisting final flash audit log to {log_path}",
                file=sys.stderr,
            )
            return False
        raise
    except Exception as log_exc:
        conf_seq, conf_ts, new_reserved, _outcome = _reconcile_persisted_checkpoint(
            log_path,
            operation_id=str(report.get("operation_id") or ""),
            prev_seq=prev_seq,
            prev_ts=prev_ts,
            candidate_seq=candidate_seq,
            candidate_ts=now,
            prev_reserved_seq=prev_reserved,
        )
        report["checkpoint_sequence"] = conf_seq
        report["last_checkpoint_at_utc"] = conf_ts
        if reserved_seq_box is not None:
            reserved_seq_box[0] = new_reserved
        errs = report.setdefault("logging_errors", [])
        errs.append(
            {
                "stage": stage or report.get("active_stage") or "finalize",
                "timestamp_utc": now,
                "error": _format_exception(log_exc),
            }
        )
        print(f"WARNING: Failed to persist flash audit log to {log_path}: {log_exc}", file=sys.stderr)
        return False


def new_flash_report(
    *,
    is_stock_restore: bool,
    target_32k: Optional[bytes] = None,
    operation_id: Optional[str] = None,
    initial_checkpoint_sequence: int = 0,
    initial_checkpoint_at_utc: Optional[str] = None,
) -> Dict:
    """Create a structured telemetry report dictionary with UTC timestamps and progress metadata."""
    now = _utc_now_iso()
    return {
        "operation_id": operation_id or str(uuid.uuid4()),
        "tool_version": __version__,
        "started_at_utc": now,
        "updated_at_utc": now,
        "finished_at_utc": None,
        "status": "in_progress",
        "active_stage": "validation",
        "last_completed_stage": None,
        "last_verified_region": None,
        "final_audit_status": "pending",
        "hardware_operation_completed": False,
        "telemetry_interrupted": False,
        "destructive_write_started": False,
        "checkpoint_sequence": initial_checkpoint_sequence,
        "last_checkpoint_at_utc": initial_checkpoint_at_utc,
        "interruption_type": None,
        "failed_stage": None,
        "original_error": None,
        "rollback_attempted": False,
        "rollback_succeeded": None,
        "rollback_report": None,
        "secondary_rollback_error": None,
        "logging_errors": [],
        "final_known_state": "unmodified_before_write",
        "is_stock_restore": is_stock_restore,
        "matched_profile": None,
        "target_sha256": sha256_hex(target_32k) if target_32k else None,
        "target_crc16_usb": None,
    }


def _build_approved_targets(stock_vl103: bytes) -> Dict[str, bytes]:
    """Deterministically rebuild the approved V7-SF-HPD2 target from the verified stock slice."""
    rebuilt, _ = build_v7_sf_hpd2(stock_vl103, allow_synthetic=False)
    if sha256_hex(rebuilt) != V7_SF_HPD2_SHA256:
        raise SafetyViolationError("Internal safety error: rebuilt V7-SF-HPD2 SHA-256 mismatch")
    return {"v7-sf-hpd2": rebuilt}


def _match_approved_target(
    stock_vl103: bytes,
    target_32k: bytes,
    *,
    is_stock_restore: bool,
) -> str:
    """Require `target_32k` to match either stock (restore) or deterministically rebuilt V7-SF-HPD2."""
    if is_stock_restore:
        if target_32k != stock_vl103:
            raise SafetyViolationError(
                "Restore target does not match the verified stock VL103 image from the backup."
            )
        return "stock"

    candidates = _build_approved_targets(stock_vl103)
    for pname, expected_bytes in candidates.items():
        if target_32k == expected_bytes:
            return pname

    expected_desc = ", ".join(f"{k}={sha256_hex(v)[:12]}" for k, v in candidates.items())
    raise SafetyViolationError(
        "Refusing to flash unverified image: target SHA-256 "
        f"({sha256_hex(target_32k)}) does not match the approved V7-SF-HPD2 build from your stock backup "
        f"({expected_desc})."
    )


def flash_vl103_guarded(
    spi: SpiTransport,
    backup_512k: bytes,
    target_32k: bytes,
    *,
    acknowledge_brick_risk: bool,
    is_stock_restore: bool = False,
    clear_fw2_on_stock: bool = False,
    log_path: Optional[Path] = None,
    protected_paths: Optional[Sequence[Optional[Path]]] = None,
    operation_id: Optional[str] = None,
    initial_checkpoint_sequence: int = 0,
    initial_checkpoint_at_utc: Optional[str] = None,
) -> Dict:
    """Execute the 4-stage guarded dual-bank VL103 flash workflow with monotonic checkpoints."""
    report = new_flash_report(
        is_stock_restore=is_stock_restore,
        target_32k=target_32k,
        operation_id=operation_id,
        initial_checkpoint_sequence=initial_checkpoint_sequence,
        initial_checkpoint_at_utc=initial_checkpoint_at_utc,
    )
    current_stage = "validation"
    log_path_verified_safe = False
    destructive_write_started = False
    in_flight_error = False
    reserved_seq_box: List[int] = [initial_checkpoint_sequence]

    def _set_stage(stage: str) -> None:
        nonlocal current_stage
        current_stage = stage
        report["active_stage"] = stage

    def _checkpoint(
        *,
        mandatory: bool = False,
        revert_state_on_abort: Optional[str] = None,
    ) -> None:
        now = _utc_now_iso()
        report["updated_at_utc"] = now
        if log_path is None or not log_path_verified_safe:
            return
        if mandatory:
            prev_seq = int(report["checkpoint_sequence"])
            prev_ts = report["last_checkpoint_at_utc"]
            prev_reserved = reserved_seq_box[0]
            candidate_seq = max(prev_seq, prev_reserved) + 1
            report["checkpoint_sequence"] = candidate_seq
            report["last_checkpoint_at_utc"] = now
            try:
                _persist_report_atomic(log_path, report)
                reserved_seq_box[0] = max(reserved_seq_box[0], candidate_seq)
            except Exception as log_exc:
                conf_seq, conf_ts, new_reserved, _outcome = _reconcile_persisted_checkpoint(
                    log_path,
                    operation_id=str(report["operation_id"]),
                    prev_seq=prev_seq,
                    prev_ts=prev_ts,
                    candidate_seq=candidate_seq,
                    candidate_ts=now,
                    prev_reserved_seq=prev_reserved,
                )
                report["checkpoint_sequence"] = conf_seq
                report["last_checkpoint_at_utc"] = conf_ts
                reserved_seq_box[0] = new_reserved
                if revert_state_on_abort is not None:
                    report["final_known_state"] = revert_state_on_abort
                report["logging_errors"].append(
                    {
                        "stage": current_stage,
                        "timestamp_utc": now,
                        "error": _format_exception(log_exc),
                    }
                )
                raise SafetyViolationError(
                    f"Aborting before {current_stage}: mandatory --log checkpoint at '{log_path}' is unavailable "
                    f"(state preserved: {report['final_known_state']}): {log_exc}"
                ) from log_exc
            except KeyboardInterrupt:
                conf_seq, conf_ts, new_reserved, _outcome = _reconcile_persisted_checkpoint(
                    log_path,
                    operation_id=str(report["operation_id"]),
                    prev_seq=prev_seq,
                    prev_ts=prev_ts,
                    candidate_seq=candidate_seq,
                    candidate_ts=now,
                    prev_reserved_seq=prev_reserved,
                )
                report["checkpoint_sequence"] = conf_seq
                report["last_checkpoint_at_utc"] = conf_ts
                reserved_seq_box[0] = new_reserved
                if revert_state_on_abort is not None:
                    report["final_known_state"] = revert_state_on_abort
                raise
        else:
            _persist_report_safely(
                log_path,
                report,
                stage=current_stage,
                reserved_seq_box=reserved_seq_box,
            )

    try:
        assert_log_path_safe(log_path, protected_paths)
        log_path_verified_safe = True
        _checkpoint(mandatory=True, revert_state_on_abort="unmodified_before_write")

        if not acknowledge_brick_risk:
            raise SafetyViolationError(
                "Flashing blocked: caller must explicitly acknowledge brick risk "
                "(--i-understand-brick-risk)."
            )
        if len(backup_512k) != SPI_FLASH_SIZE:
            raise SafetyViolationError(f"Backup must be exactly {SPI_FLASH_SIZE} bytes (512 KiB)")
        if len(target_32k) != VL103_IMAGE_SIZE:
            raise SafetyViolationError(f"Target image must be exactly {VL103_IMAGE_SIZE} bytes (32 KiB)")

        stock_vl103 = backup_512k[VL103_FW1_START:VL103_FW1_END]
        stock_sha = sha256_hex(stock_vl103)
        stock_crc_ok, stock_crc, _ = verify_vl103_crc(stock_vl103)
        if not stock_crc_ok or stock_sha != STOCK_VL103_SHA256 or stock_crc != STOCK_VL103_CRC16_USB:
            raise SafetyViolationError(
                "Backup FW1 slice does not match verified Baseus BS-OH102 stock VL103 138.81.2.38 "
                f"(got sha256={stock_sha}, crc=0x{stock_crc:04X}). Refusing to flash."
            )

        target_crc_ok, target_crc, _ = verify_vl103_crc(target_32k)
        if not target_crc_ok:
            raise SafetyViolationError("Target 32 KiB image failed CRC-16/USB validation")
        report["target_crc16_usb"] = f"0x{target_crc:04X}"

        report["matched_profile"] = _match_approved_target(
            stock_vl103,
            target_32k,
            is_stock_restore=is_stock_restore,
        )
        report["last_completed_stage"] = "validation"
        _checkpoint(mandatory=True, revert_state_on_abort="unmodified_before_write")

        _set_stage("stage1_preflight")
        t1 = time.perf_counter()
        jedec = spi.read_jedec()
        sr1 = spi.read_sr1()
        sr2 = spi.read_sr2()
        if jedec[:3] != EXPECTED_JEDEC_P25Q40H:
            raise SafetyViolationError(f"Unexpected SPI JEDEC ID: {jedec.hex()} (expected 856013)")
        if sr1 != 0x00 or sr2 != 0x00:
            raise SafetyViolationError(
                f"Unexpected SPI status registers before flash: SR1=0x{sr1:02X}, SR2=0x{sr2:02X}"
            )

        live_before = spi.read_range(0, SPI_FLASH_SIZE)
        if live_before[:VL822_REGION_END] != backup_512k[:VL822_REGION_END]:
            raise SafetyViolationError(
                "ABORT: Live VL822 region (0x00000..0x1FFFF) differs from supplied 512 KiB backup!"
            )
        if live_before[VL103_FW2_END:] != b"\xff" * (SPI_FLASH_SIZE - VL103_FW2_END):
            raise SafetyViolationError(
                "ABORT: Live SPI tail (0x30000..0x7FFFF) is not 100% 0xFF!"
            )

        report["stage1_preflight"] = {
            "jedec_hex": jedec.hex(),
            "sr1": f"0x{sr1:02X}",
            "sr2": f"0x{sr2:02X}",
            "vl822_region_matches_backup": True,
            "tail_30000_7ffff_all_ff": True,
            "live_fw1_sha256_before": sha256_hex(live_before[VL103_FW1_START:VL103_FW1_END]),
            "live_fw2_is_stock_before": live_before[VL103_FW2_START:VL103_FW2_END] == stock_vl103,
            "elapsed_ms": round((time.perf_counter() - t1) * 1000.0, 1),
        }
        report["last_completed_stage"] = "stage1_preflight"
        report["last_verified_region"] = "preflight_full_512k"
        _checkpoint(mandatory=True, revert_state_on_abort="unmodified_before_write")

        _set_stage("stage2_fw2_stock_mirror")
        if not is_stock_restore:
            if live_before[VL103_FW2_START:VL103_FW2_END] == stock_vl103:
                report["stage2_fw2_stock_mirror"] = {
                    "status": "already_present_and_verified",
                    "sha256": STOCK_VL103_SHA256,
                }
            else:
                report["final_known_state"] = "fw2_write_in_progress_uncertain_fw1_unmodified"
                _checkpoint(mandatory=True, revert_state_on_abort="unmodified_before_write")
                destructive_write_started = True
                report["destructive_write_started"] = True
                report["stage2_fw2_stock_mirror"] = write_vl103_bank_verified(
                    spi, VL103_FW2_START, stock_vl103, "FW2_stock_fallback"
                )
            report["last_completed_stage"] = "stage2_fw2_stock_mirror"
            report["last_verified_region"] = "fw2_28000_2ffff_stock"
            report["final_known_state"] = "fw2_stock_verified_fw1_unchanged"
            _checkpoint(mandatory=False)

        _set_stage("stage3_fw1_flash")
        pre_fw1_verified_state = (
            "unmodified_before_write" if is_stock_restore else "fw2_stock_verified_fw1_unchanged"
        )
        report["final_known_state"] = (
            "fw1_restore_in_progress_uncertain"
            if is_stock_restore
            else "fw1_write_in_progress_uncertain_fw2_stock_present"
        )
        _checkpoint(mandatory=True, revert_state_on_abort=pre_fw1_verified_state)
        destructive_write_started = True
        report["destructive_write_started"] = True
        try:
            report["stage3_fw1_flash"] = write_vl103_bank_verified(
                spi,
                VL103_FW1_START,
                target_32k,
                "FW1_stock_restore" if is_stock_restore else f"FW1_{report['matched_profile']}",
            )
            report["last_completed_stage"] = "stage3_fw1_flash"
            report["last_verified_region"] = (
                "fw1_20000_27fff_stock" if is_stock_restore else "fw1_20000_27fff_target"
            )
            report["final_known_state"] = (
                "fw1_stock_verified_fw2_preserved"
                if is_stock_restore
                else "fw1_written_pending_final_audit"
            )
            _checkpoint(mandatory=False)
        except Exception as exc:
            report["failed_stage"] = current_stage
            report["original_error"] = _format_exception(exc)
            if not is_stock_restore:
                _set_stage("stage3_fw1_rollback")
                report["rollback_attempted"] = True
                report["final_known_state"] = "fw1_rollback_in_progress_uncertain_fw2_stock_present"
                try:
                    # Emergency rollback proceeds on storage errors (OSError),
                    # while an explicit Ctrl+C is recorded without extra writes.
                    _checkpoint(mandatory=False)
                    rb_rep = write_vl103_bank_verified(
                        spi, VL103_FW1_START, stock_vl103, "FW1_auto_rollback_stock"
                    )
                    report["rollback_succeeded"] = True
                    report["rollback_report"] = rb_rep
                    report["status"] = "failed_rolled_back"
                    report["last_verified_region"] = "fw1_20000_27fff_stock_rollback"
                    report["final_known_state"] = "fw1_rolled_back_to_stock_and_fw2_stock"
                except Exception as rb_exc:
                    report["rollback_succeeded"] = False
                    report["secondary_rollback_error"] = _format_exception(rb_exc)
                    report["status"] = "failed_rollback_failed"
                    report["final_known_state"] = "fw1_uncertain_rollback_failed_fw2_stock_present"
                except KeyboardInterrupt as rb_kbd:
                    report["rollback_succeeded"] = False
                    report["secondary_rollback_error"] = _format_exception(rb_kbd)
                    report["interruption_type"] = "KeyboardInterrupt"
                    report["status"] = "interrupted"
                    report["final_known_state"] = "fw1_uncertain_rollback_interrupted_fw2_stock_present"
                    raise
            else:
                report["status"] = "failed"
                report["final_known_state"] = "fw1_restore_interrupted_uncertain"
            raise

        if is_stock_restore and clear_fw2_on_stock:
            _set_stage("stage3b_fw2_clear")
            report["final_known_state"] = "fw1_stock_written_fw2_clear_in_progress_uncertain"
            _checkpoint(mandatory=True, revert_state_on_abort="fw1_stock_verified_fw2_preserved")
            for s_addr in range(VL103_FW2_START, VL103_FW2_END, SPI_SECTOR_SIZE):
                spi.erase_4k_guarded(s_addr)
            fw2_erased = spi.read_range(VL103_FW2_START, VL103_IMAGE_SIZE) == b"\xff" * VL103_IMAGE_SIZE
            report["stage3b_fw2_erased"] = fw2_erased
            if not fw2_erased:
                raise RuntimeError("Stage 3b FW2 clear verification failed: FW2 is not 100% 0xFF")
            report["last_completed_stage"] = "stage3b_fw2_clear"
            report["last_verified_region"] = "fw2_28000_2ffff_erased"
            report["final_known_state"] = "fw1_stock_and_fw2_cleared_pending_final_audit"
            _checkpoint(mandatory=False)

        _set_stage("stage4_full_512k_audit")
        t4 = time.perf_counter()
        live_after = spi.read_range(0, SPI_FLASH_SIZE)
        sr1_after = spi.read_sr1()
        sr2_after = spi.read_sr2()
        jedec_after = spi.read_jedec()

        vl822_ok = live_after[:VL822_REGION_END] == backup_512k[:VL822_REGION_END]
        fw1_ok = live_after[VL103_FW1_START:VL103_FW1_END] == target_32k
        if is_stock_restore and clear_fw2_on_stock:
            fw2_ok = live_after[VL103_FW2_START:VL103_FW2_END] == b"\xff" * VL103_IMAGE_SIZE
        elif is_stock_restore:
            fw2_ok = live_after[VL103_FW2_START:VL103_FW2_END] in (
                stock_vl103,
                b"\xff" * VL103_IMAGE_SIZE,
            )
        else:
            fw2_ok = live_after[VL103_FW2_START:VL103_FW2_END] == stock_vl103
        tail_ok = live_after[VL103_FW2_END:] == b"\xff" * (SPI_FLASH_SIZE - VL103_FW2_END)
        status_ok = (
            sr1_after == 0x00 and sr2_after == 0x00 and jedec_after[:3] == EXPECTED_JEDEC_P25Q40H
        )

        all_ok = bool(vl822_ok and fw1_ok and fw2_ok and tail_ok and status_ok)
        report["stage4_full_512k_audit"] = {
            "vl822_00000_1ffff_matches_backup": vl822_ok,
            "fw1_20000_27fff_matches_target": fw1_ok,
            "fw1_sha256": sha256_hex(live_after[VL103_FW1_START:VL103_FW1_END]),
            "fw2_28000_2ffff_valid": fw2_ok,
            "fw2_sha256": sha256_hex(live_after[VL103_FW2_START:VL103_FW2_END]),
            "tail_30000_7ffff_all_ff": tail_ok,
            "jedec_hex": jedec_after.hex(),
            "sr1": f"0x{sr1_after:02X}",
            "sr2": f"0x{sr2_after:02X}",
            "full_512k_sha256": sha256_hex(live_after),
            "elapsed_ms": round((time.perf_counter() - t4) * 1000.0, 1),
            "ALL_CHECKS_PASSED": all_ok,
        }
        if not all_ok:
            report["final_audit_status"] = "failed"
            report["final_known_state"] = "post_write_audit_failed_do_not_unplug"
            raise RuntimeError(
                f"STAGE 4 AUDIT FAILED - DO NOT UNPLUG HUB: {json.dumps(report['stage4_full_512k_audit'])}"
            )

        report["last_completed_stage"] = "stage4_full_512k_audit"
        report["last_verified_region"] = "full_512k_post_flash"
        report["final_audit_status"] = "passed"
        report["hardware_operation_completed"] = True
        report["status"] = "succeeded"
        report["active_stage"] = None
        report["final_known_state"] = (
            "fw1_stock_restored_fw2_erased"
            if (is_stock_restore and clear_fw2_on_stock)
            else ("fw1_stock_restored" if is_stock_restore else "fw1_verified_target_and_fw2_stock")
        )
        return report
    except KeyboardInterrupt as kbd_exc:
        in_flight_error = True
        if report["failed_stage"] is None:
            report["failed_stage"] = current_stage
        if report["original_error"] is None:
            report["original_error"] = _format_exception(kbd_exc)
        report["interruption_type"] = "KeyboardInterrupt"
        report["status"] = "interrupted"
        raise
    except Exception as exc:
        in_flight_error = True
        if report["failed_stage"] is None:
            report["failed_stage"] = current_stage
        if report["original_error"] is None:
            report["original_error"] = _format_exception(exc)
        if current_stage == "stage4_full_512k_audit":
            report["final_audit_status"] = "failed"
            report["final_known_state"] = "post_write_audit_failed_do_not_unplug"
        if report["status"] == "in_progress":
            report["status"] = (
                "failed_preflight"
                if (not destructive_write_started and current_stage in ("validation", "stage1_preflight"))
                else "failed"
            )
        raise
    finally:
        finished = _utc_now_iso()
        report["finished_at_utc"] = finished
        report["updated_at_utc"] = finished
        if log_path_verified_safe:
            try:
                saved = _persist_report_safely(
                    log_path,
                    report,
                    stage=current_stage if in_flight_error else "finalize",
                    suppress_interrupt=in_flight_error,
                    reserved_seq_box=reserved_seq_box,
                )
            except KeyboardInterrupt as fin_kbd:
                # First Ctrl+C occurred during final persistence after hardware audit completed.
                # Preserve verified hardware evidence, record telemetry interruption, and perform
                # at most ONE bounded telemetry-only retry without any SPI operations.
                report["status"] = "interrupted"
                report["interruption_type"] = "KeyboardInterrupt"
                report["telemetry_interrupted"] = True
                if report["failed_stage"] is None:
                    report["failed_stage"] = "finalize"
                if report["original_error"] is None:
                    report["original_error"] = _format_exception(fin_kbd)
                _persist_report_safely(
                    log_path,
                    report,
                    stage="finalize_retry",
                    suppress_interrupt=True,
                    reserved_seq_box=reserved_seq_box,
                )
                raise
            else:
                # A transient I/O error or a secondary interrupt during teardown
                # may leave the previous checkpoint on disk. Retry only the log.
                if not saved:
                    _persist_report_safely(
                        log_path,
                        report,
                        stage="finalize_retry",
                        suppress_interrupt=in_flight_error,
                        reserved_seq_box=reserved_seq_box,
                    )
