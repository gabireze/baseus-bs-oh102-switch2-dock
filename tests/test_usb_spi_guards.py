"""Unit tests proving hard safety locks, atomic checkpoints, crash survival, and telemetry in usb_spi."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from importlib import resources
from pathlib import Path

import pytest

from oh102_sw2 import __version__, cli, usb_spi
from oh102_sw2.constants import (
    EXPECTED_JEDEC_P25Q40H,
    SPI_FLASH_SIZE,
    SPI_SECTOR_SIZE,
    VL103_FW1_END,
    VL103_FW1_START,
    VL103_FW2_END,
    VL103_FW2_START,
    VL822_REGION_END,
)
from oh102_sw2.crc import patch_vl103_crc
from oh102_sw2.patcher import default_asm_path
from oh102_sw2.usb_spi import (
    SafetyViolationError,
    assert_erase_address_allowed,
    assert_log_path_safe,
    assert_program_address_allowed,
    flash_vl103_guarded,
    read_and_verify_double_dump,
)


class FakeSpiFlash:
    def __init__(
        self,
        initial: bytes,
        *,
        jedec: bytes = EXPECTED_JEDEC_P25Q40H + b"\x85",
        sr1: int = 0x00,
        sr2: int = 0x00,
        fail_erase_at: int | None = None,
        fail_program_at: int | None = None,
        fail_program_times: int = 1,
        flip_on_second_read: bool = False,
        corrupt_after_full_reads: int | None = None,
    ):
        self.mem = bytearray(initial)
        self.jedec = jedec
        self.sr1 = sr1
        self.sr2 = sr2
        self.fail_erase_at = fail_erase_at
        self.fail_program_at = fail_program_at
        self.fail_program_remaining = fail_program_times
        self.flip_on_second_read = flip_on_second_read
        self.corrupt_after_full_reads = corrupt_after_full_reads
        self._full_reads = 0
        self.ops: list[tuple[str, int]] = []

    def read_jedec(self) -> bytes:
        return self.jedec

    def read_sr1(self) -> int:
        return self.sr1

    def read_sr2(self) -> int:
        return self.sr2

    def read_range(self, start: int, length: int) -> bytes:
        data = bytearray(self.mem[start : start + length])
        if start == 0 and length == SPI_FLASH_SIZE:
            self._full_reads += 1
            if self.flip_on_second_read and self._full_reads == 2:
                data[0x1000] ^= 0x01
            if self.corrupt_after_full_reads is not None and self._full_reads == self.corrupt_after_full_reads:
                data[VL103_FW1_START + 0x10] ^= 0xFF
        return bytes(data)

    def erase_4k_guarded(self, addr: int) -> tuple[int, float]:
        assert_erase_address_allowed(addr)
        if self.fail_erase_at == addr:
            raise RuntimeError(f"Simulated USB drop during Sector Erase at 0x{addr:06X}")
        self.ops.append(("erase", addr))
        self.mem[addr : addr + SPI_SECTOR_SIZE] = b"\xff" * SPI_SECTOR_SIZE
        return 1, 15.0

    def program_64_guarded(self, addr: int, data: bytes) -> tuple[int, float]:
        assert_program_address_allowed(addr, len(data))
        if self.fail_program_at == addr and self.fail_program_remaining > 0:
            self.fail_program_remaining -= 1
            raise RuntimeError("Simulated USB transfer drop")
        self.ops.append(("program", addr))
        for i, b in enumerate(data):
            self.mem[addr + i] &= b
        return 1, 2.5


def _patch_synth_approved(monkeypatch, synthetic_vl103_rom: bytes, target_bytes: bytes) -> None:
    synth_sha = hashlib.sha256(synthetic_vl103_rom).hexdigest()
    synth_crc = int.from_bytes(synthetic_vl103_rom[-2:], "little")
    monkeypatch.setattr(usb_spi, "STOCK_VL103_SHA256", synth_sha)
    monkeypatch.setattr(usb_spi, "STOCK_VL103_CRC16_USB", synth_crc)
    monkeypatch.setattr(usb_spi, "_build_approved_targets", lambda _stock: {"v7-sf-hpd2": target_bytes})


def _make_target(synthetic_vl103_rom: bytes, byte0: int = 0x22) -> bytes:
    target = bytearray(synthetic_vl103_rom)
    target[0x7000] = byte0
    patch_vl103_crc(target)
    return bytes(target)


def test_bundled_package_asm_matches_repo_firmware_file():
    pkg_text = resources.files("oh102_sw2").joinpath("asm", "baseus_v7_sf_hpd2.asm").read_text(encoding="utf-8")
    repo_text = default_asm_path().read_text(encoding="utf-8")
    assert pkg_text == repo_text


@pytest.mark.parametrize("bad_addr", [0x00000, 0x02000, 0x1F000, 0x20040, 0x30000, 0x7F000])
def test_hard_erase_lock(bad_addr: int):
    with pytest.raises(SafetyViolationError, match="HARD SAFETY LOCK"):
        assert_erase_address_allowed(bad_addr)


@pytest.mark.parametrize("bad_addr", [0x00000, 0x1FFC0, 0x20001, 0x30000, 0x7FFC0])
def test_hard_program_lock(bad_addr: int):
    with pytest.raises(SafetyViolationError, match="HARD SAFETY LOCK"):
        assert_program_address_allowed(bad_addr, 64)


def test_double_read_dump_and_corruption_detection(synthetic_spi_512k: bytes):
    data, rep = read_and_verify_double_dump(FakeSpiFlash(synthetic_spi_512k))
    assert data == synthetic_spi_512k and rep["double_read_verified"] is True

    with pytest.raises(SafetyViolationError, match="Double-read verification FAILED"):
        read_and_verify_double_dump(FakeSpiFlash(synthetic_spi_512k, flip_on_second_read=True))


def test_public_api_does_not_expose_approved_targets(synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes):
    spi = FakeSpiFlash(synthetic_spi_512k)
    with pytest.raises(TypeError, match="approved_targets"):
        flash_vl103_guarded(  # type: ignore[call-arg]
            spi,
            synthetic_spi_512k,
            synthetic_vl103_rom,
            acknowledge_brick_risk=True,
            approved_targets={"custom": synthetic_vl103_rom},
        )


def test_log_path_protection_blocks_backup_image_equivalent_and_symlink(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    backup_file = tmp_path / "factory_backup.bin"
    image_file = tmp_path / "v7_target.bin"
    backup_file.write_bytes(synthetic_spi_512k)
    target_bytes = _make_target(synthetic_vl103_rom)
    image_file.write_bytes(target_bytes)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, target_bytes)

    for candidate in (
        backup_file,
        image_file,
        tmp_path / "." / "factory_backup.bin",
        tmp_path / "nested" / ".." / "v7_target.bin",
    ):
        with pytest.raises(SafetyViolationError, match="Refusing to overwrite protected input file"):
            assert_log_path_safe(candidate, (backup_file, image_file))

    if os.name == "nt":
        with pytest.raises(SafetyViolationError, match="Refusing to overwrite protected input file"):
            assert_log_path_safe(tmp_path / "FACTORY_BACKUP.BIN", (backup_file, image_file))

    link_path = tmp_path / "alias_to_backup.json"
    try:
        link_path.symlink_to(backup_file)
    except OSError:
        link_path = None
    if link_path is not None:
        with pytest.raises(SafetyViolationError, match="Refusing to overwrite protected input file"):
            assert_log_path_safe(link_path, (backup_file, image_file))

    spi = FakeSpiFlash(synthetic_spi_512k)
    with pytest.raises(SafetyViolationError, match="Refusing to overwrite protected input file"):
        flash_vl103_guarded(
            spi,
            synthetic_spi_512k,
            target_bytes,
            acknowledge_brick_risk=True,
            log_path=backup_file,
            protected_paths=(backup_file, image_file),
        )
    assert spi.ops == []
    assert backup_file.read_bytes() == synthetic_spi_512k
    assert image_file.read_bytes() == target_bytes


def test_unavailable_log_path_aborts_preventively_before_spi_write(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _make_target(synthetic_vl103_rom)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, target_bytes)
    spi = FakeSpiFlash(synthetic_spi_512k)

    with pytest.raises(SafetyViolationError, match="existing directory"):
        flash_vl103_guarded(
            spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=tmp_path
        )
    assert spi.ops == []

    blocker_file = tmp_path / "not_a_dir"
    blocker_file.write_text("occupied", encoding="utf-8")
    with pytest.raises(SafetyViolationError, match="unavailable"):
        flash_vl103_guarded(
            spi,
            synthetic_spi_512k,
            target_bytes,
            acknowledge_brick_risk=True,
            log_path=blocker_file / "report.json",
        )
    assert spi.ops == []


def test_cli_init_failures_persist_structured_json_log(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    log_missing = tmp_path / "missing_backup.json"
    rc = cli.main(
        [
            "flash",
            "--backup",
            str(tmp_path / "does_not_exist.bin"),
            "--image",
            str(tmp_path / "img.bin"),
            "--log",
            str(log_missing),
            "--i-understand-brick-risk",
        ]
    )
    assert rc == 1
    rep1 = json.loads(log_missing.read_text(encoding="utf-8"))
    assert rep1["status"] == "failed_before_flash"
    assert rep1["failed_stage"] == "cli_init_read_files"
    assert rep1["final_known_state"] == "unmodified_before_write"
    assert rep1["tool_version"] == __version__
    assert rep1["operation_id"] and rep1["started_at_utc"] and rep1["finished_at_utc"]
    assert rep1["final_audit_status"] == "pending"

    backup_file = tmp_path / "stock.bin"
    backup_file.write_bytes(synthetic_spi_512k)
    monkeypatch.setattr(
        cli,
        "discover_billboard_device",
        lambda: (_ for _ in ()).throw(RuntimeError("No active USB\\VID_2109&PID_8818 device found")),
    )
    log_winusb = tmp_path / "winusb_fail.json"
    rc2 = cli.main(
        [
            "restore",
            "--backup",
            str(backup_file),
            "--log",
            str(log_winusb),
            "--i-understand-brick-risk",
        ]
    )
    assert rc2 == 1
    rep2 = json.loads(log_winusb.read_text(encoding="utf-8"))
    assert rep2["status"] == "failed_before_flash"
    assert rep2["failed_stage"] == "cli_init_winusb_open"
    assert rep2["final_known_state"] == "unmodified_before_write"

    rc3 = cli.main(
        [
            "restore",
            "--backup",
            str(backup_file),
            "--log",
            str(backup_file),
            "--i-understand-brick-risk",
        ]
    )
    assert rc3 == 1
    assert backup_file.read_bytes() == synthetic_spi_512k


def test_guarded_flash_rejects_arbitrary_crc_valid_image(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    approved = _make_target(synthetic_vl103_rom, 0x22)
    unapproved = _make_target(synthetic_vl103_rom, 0x00)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, approved)

    log_file = tmp_path / "reject.json"
    spi = FakeSpiFlash(synthetic_spi_512k)
    with pytest.raises(SafetyViolationError, match="Refusing to flash unverified image"):
        flash_vl103_guarded(
            spi,
            synthetic_spi_512k,
            unapproved,
            acknowledge_brick_risk=True,
            log_path=log_file,
        )
    assert spi.ops == []
    saved = json.loads(log_file.read_text(encoding="utf-8"))
    assert saved["status"] == "failed_preflight"
    assert saved["failed_stage"] == "validation"
    assert saved["final_known_state"] == "unmodified_before_write"


def test_guarded_dual_bank_flash_and_restore_progress_telemetry(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _make_target(synthetic_vl103_rom)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, target_bytes)

    spi = FakeSpiFlash(synthetic_spi_512k)
    with pytest.raises(SafetyViolationError, match="--i-understand-brick-risk"):
        flash_vl103_guarded(spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=False)

    log_ok = tmp_path / "flash_ok.json"
    report = flash_vl103_guarded(
        spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_ok
    )
    assert report["status"] == "succeeded"
    assert report["tool_version"] == __version__
    assert report["operation_id"]
    assert report["started_at_utc"].endswith("Z")
    assert report["finished_at_utc"].endswith("Z")
    assert report["last_completed_stage"] == "stage4_full_512k_audit"
    assert report["last_verified_region"] == "full_512k_post_flash"
    assert report["final_audit_status"] == "passed"
    assert report["matched_profile"] == "v7-sf-hpd2"
    assert report["stage4_full_512k_audit"]["ALL_CHECKS_PASSED"] is True
    assert list(tmp_path.glob("*.tmp")) == []
    assert spi.mem[:VL822_REGION_END] == synthetic_spi_512k[:VL822_REGION_END]
    assert spi.mem[VL103_FW1_START:VL103_FW1_END] == target_bytes
    assert spi.mem[VL103_FW2_START:VL103_FW2_END] == synthetic_vl103_rom
    first_erases = [a for op, a in spi.ops if op == "erase"]
    assert first_erases[0] == VL103_FW2_START

    rst = flash_vl103_guarded(
        spi,
        synthetic_spi_512k,
        synthetic_vl103_rom,
        acknowledge_brick_risk=True,
        is_stock_restore=True,
        clear_fw2_on_stock=True,
    )
    assert rst["status"] == "succeeded"
    assert rst["final_audit_status"] == "passed"
    assert rst["final_known_state"] == "fw1_stock_restored_fw2_erased"
    assert bytes(spi.mem) == synthetic_spi_512k


def test_interruptions_across_all_stages_report_accurate_final_known_state(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _make_target(synthetic_vl103_rom)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, target_bytes)

    # 1. Stage 1 preflight failure -> unmodified_before_write
    log_s1 = tmp_path / "s1.json"
    with pytest.raises(SafetyViolationError, match="Unexpected SPI status"):
        flash_vl103_guarded(
            FakeSpiFlash(synthetic_spi_512k, sr1=0x1C),
            synthetic_spi_512k,
            target_bytes,
            acknowledge_brick_risk=True,
            log_path=log_s1,
        )
    r_s1 = json.loads(log_s1.read_text(encoding="utf-8"))
    assert r_s1["status"] == "failed_preflight"
    assert r_s1["failed_stage"] == "stage1_preflight"
    assert r_s1["last_completed_stage"] == "validation"
    assert r_s1["final_known_state"] == "unmodified_before_write"
    assert r_s1["final_audit_status"] == "pending"

    # 2. Stage 2 FW2 partial write failure -> must NEVER claim unmodified_before_write
    log_s2 = tmp_path / "s2.json"
    spi_s2 = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x28040, fail_program_times=10)
    with pytest.raises(RuntimeError, match="Simulated USB transfer drop"):
        flash_vl103_guarded(
            spi_s2, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_s2
        )
    assert bytes(spi_s2.mem) != synthetic_spi_512k
    r_s2 = json.loads(log_s2.read_text(encoding="utf-8"))
    assert r_s2["status"] == "failed"
    assert r_s2["failed_stage"] == "stage2_fw2_stock_mirror"
    assert r_s2["last_completed_stage"] == "stage1_preflight"
    assert r_s2["final_known_state"] == "fw2_write_in_progress_uncertain_fw1_unmodified"
    assert r_s2["final_known_state"] != "unmodified_before_write"
    assert r_s2["final_audit_status"] == "pending"

    # 3. Stage 3 FW1 failure + rollback succeeds
    log_s3_ok = tmp_path / "s3_ok.json"
    spi_s3_ok = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x20000, fail_program_times=1)
    with pytest.raises(RuntimeError, match="Simulated USB transfer drop"):
        flash_vl103_guarded(
            spi_s3_ok, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_s3_ok
        )
    r_s3_ok = json.loads(log_s3_ok.read_text(encoding="utf-8"))
    assert r_s3_ok["status"] == "failed_rolled_back"
    assert r_s3_ok["failed_stage"] == "stage3_fw1_flash"
    assert r_s3_ok["rollback_attempted"] is True and r_s3_ok["rollback_succeeded"] is True
    assert r_s3_ok["last_verified_region"] == "fw1_20000_27fff_stock_rollback"
    assert r_s3_ok["final_known_state"] == "fw1_rolled_back_to_stock_and_fw2_stock"

    # 4. Stage 3 FW1 failure + rollback fails
    log_s3_fail = tmp_path / "s3_fail.json"
    spi_s3_fail = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x20000, fail_program_times=10)
    with pytest.raises(RuntimeError, match="Simulated USB transfer drop"):
        flash_vl103_guarded(
            spi_s3_fail, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_s3_fail
        )
    r_s3_fail = json.loads(log_s3_fail.read_text(encoding="utf-8"))
    assert r_s3_fail["status"] == "failed_rollback_failed"
    assert "Simulated USB transfer drop" in r_s3_fail["original_error"]
    assert "Simulated USB transfer drop" in r_s3_fail["secondary_rollback_error"]
    assert r_s3_fail["final_known_state"] == "fw1_uncertain_rollback_failed_fw2_stock_present"

    # 5. Stage 3b FW2 clear interruption during restore --clear-fw2
    log_s3b = tmp_path / "s3b.json"
    spi_with_fw2 = bytearray(synthetic_spi_512k)
    spi_with_fw2[VL103_FW2_START:VL103_FW2_END] = synthetic_vl103_rom
    spi_s3b = FakeSpiFlash(bytes(spi_with_fw2), fail_erase_at=0x29000)
    with pytest.raises(RuntimeError, match="Sector Erase at 0x029000"):
        flash_vl103_guarded(
            spi_s3b,
            synthetic_spi_512k,
            synthetic_vl103_rom,
            acknowledge_brick_risk=True,
            is_stock_restore=True,
            clear_fw2_on_stock=True,
            log_path=log_s3b,
        )
    r_s3b = json.loads(log_s3b.read_text(encoding="utf-8"))
    assert r_s3b["status"] == "failed"
    assert r_s3b["failed_stage"] == "stage3b_fw2_clear"
    assert r_s3b["last_completed_stage"] == "stage3_fw1_flash"
    assert r_s3b["final_known_state"] == "fw1_stock_written_fw2_clear_in_progress_uncertain"

    # 6. Stage 4 audit failure
    log_s4 = tmp_path / "s4.json"
    spi_s4 = FakeSpiFlash(synthetic_spi_512k, corrupt_after_full_reads=2)
    with pytest.raises(RuntimeError, match="STAGE 4 AUDIT FAILED"):
        flash_vl103_guarded(
            spi_s4, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_s4
        )
    r_s4 = json.loads(log_s4.read_text(encoding="utf-8"))
    assert r_s4["status"] == "failed"
    assert r_s4["failed_stage"] == "stage4_full_512k_audit"
    assert r_s4["final_audit_status"] == "failed"
    assert r_s4["final_known_state"] == "post_write_audit_failed_do_not_unplug"


def test_finally_log_write_failure_preserves_original_exception_and_last_valid_checkpoint(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _make_target(synthetic_vl103_rom)
    _patch_synth_approved(monkeypatch, synthetic_vl103_rom, target_bytes)

    real_atomic = usb_spi._persist_report_atomic

    def flaky_atomic(path: Path, rep: dict) -> None:
        if rep.get("finished_at_utc") is not None:
            raise OSError("Simulated disk full during final log write")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", flaky_atomic)
    log_file = tmp_path / "flaky.json"
    spi = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x20000, fail_program_times=1)
    with pytest.raises(RuntimeError, match="Simulated USB transfer drop"):
        flash_vl103_guarded(
            spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_file
        )
    assert list(tmp_path.glob("*.tmp")) == []
    preserved = json.loads(log_file.read_text(encoding="utf-8"))
    assert preserved["status"] == "in_progress"
    assert preserved["final_known_state"] == "fw1_rollback_in_progress_uncertain_fw2_stock_present"


@pytest.mark.parametrize(
    ("kill_at_addr", "expected_state", "expected_last_stage"),
    [
        (0x28040, "fw2_write_in_progress_uncertain_fw1_unmodified", "stage1_preflight"),
        (0x20040, "fw1_write_in_progress_uncertain_fw2_stock_present", "stage2_fw2_stock_mirror"),
    ],
)
def test_abrupt_subprocess_termination_preserves_valid_atomic_checkpoint(
    tmp_path: Path, kill_at_addr: int, expected_state: str, expected_last_stage: str
):
    """Kill a child process via os._exit() mid-SPI write (skipping finally) on virtual SPI only."""
    log_file = tmp_path / f"crash_{kill_at_addr:06x}.json"
    worker_script = f"""
import hashlib, os
from pathlib import Path
from oh102_sw2 import usb_spi
from oh102_sw2.constants import EXPECTED_JEDEC_P25Q40H, SPI_FLASH_SIZE, SPI_SECTOR_SIZE, VL103_FW1_START, VL103_FW1_END, VL103_IMAGE_SIZE
from oh102_sw2.crc import patch_vl103_crc

rom = bytearray(b"\\xff" * VL103_IMAGE_SIZE)
rom[0x0000:0x7000] = b"\\x00" * 0x7000
patch_vl103_crc(rom)
stock = bytes(rom)
target = bytearray(stock)
target[0x7000] = 0x22
patch_vl103_crc(target)
target_bytes = bytes(target)

spi_img = bytearray(b"\\xff" * SPI_FLASH_SIZE)
spi_img[0x00000:0x00010] = b"SYNTH_VL822_HDR!"
spi_img[VL103_FW1_START:VL103_FW1_END] = stock

usb_spi.STOCK_VL103_SHA256 = hashlib.sha256(stock).hexdigest()
usb_spi.STOCK_VL103_CRC16_USB = int.from_bytes(stock[-2:], "little")
usb_spi._build_approved_targets = lambda _s: {{"v7-sf-hpd2": target_bytes}}

class CrashingVirtualSpi:
    def __init__(self, initial):
        self.mem = bytearray(initial)
    def read_jedec(self): return EXPECTED_JEDEC_P25Q40H + b"\\x85"
    def read_sr1(self): return 0x00
    def read_sr2(self): return 0x00
    def read_range(self, start, length): return bytes(self.mem[start:start+length])
    def erase_4k_guarded(self, addr):
        usb_spi.assert_erase_address_allowed(addr)
        self.mem[addr:addr+SPI_SECTOR_SIZE] = b"\\xff" * SPI_SECTOR_SIZE
        return 1, 1.0
    def program_64_guarded(self, addr, data):
        usb_spi.assert_program_address_allowed(addr, len(data))
        if addr == {kill_at_addr}:
            os._exit(99)
        for i, b in enumerate(data):
            self.mem[addr + i] &= b
        return 1, 1.0

usb_spi.flash_vl103_guarded(
    CrashingVirtualSpi(bytes(spi_img)),
    bytes(spi_img),
    target_bytes,
    acknowledge_brick_risk=True,
    log_path=Path({str(log_file)!r}),
)
"""
    proc = subprocess.run([sys.executable, "-c", worker_script], capture_output=True, text=True)
    assert proc.returncode == 99
    assert log_file.is_file()
    assert list(tmp_path.glob("*.tmp")) == []
    checkpoint = json.loads(log_file.read_text(encoding="utf-8"))
    assert checkpoint["status"] == "in_progress"
    assert checkpoint["finished_at_utc"] is None
    assert checkpoint["final_known_state"] == expected_state
    assert checkpoint["last_completed_stage"] == expected_last_stage
    assert checkpoint["final_audit_status"] == "pending"
    assert checkpoint["tool_version"] == __version__
    assert checkpoint["operation_id"]
    assert checkpoint["started_at_utc"].endswith("Z")
