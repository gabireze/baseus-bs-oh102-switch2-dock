"""Regression tests for v0.1.3 transactional checkpoints (Group A), KeyboardInterrupt (Group B),
and combined abrupt subprocess termination (Group C) using exclusively virtual SPI memory.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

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
    VL103_IMAGE_SIZE,
    VL822_REGION_END,
)
from oh102_sw2.crc import patch_vl103_crc
from oh102_sw2.usb_spi import (
    SafetyViolationError,
    assert_erase_address_allowed,
    assert_program_address_allowed,
    flash_vl103_guarded,
)


class ScriptedSpiFlash:
    """In-memory virtual SPI flash supporting fault/interrupt injection at any read/erase/program point."""

    def __init__(
        self,
        initial: bytes,
        *,
        on_read: Optional[Callable[[int, int, int], None]] = None,
        on_erase: Optional[Callable[[int, int], None]] = None,
        on_program: Optional[Callable[[int, int], None]] = None,
        on_jedec: Optional[Callable[[int], None]] = None,
    ):
        assert len(initial) == SPI_FLASH_SIZE
        self.mem = bytearray(initial)
        self.on_read = on_read
        self.on_erase = on_erase
        self.on_program = on_program
        self.on_jedec = on_jedec
        self.ops: list[tuple[str, int]] = []
        self._read_calls = 0
        self._erase_calls = 0
        self._program_calls = 0
        self._jedec_calls = 0

    def read_jedec(self) -> bytes:
        self._jedec_calls += 1
        if self.on_jedec is not None:
            self.on_jedec(self._jedec_calls)
        return EXPECTED_JEDEC_P25Q40H + b"\x85"

    def read_sr1(self) -> int:
        return 0x00

    def read_sr2(self) -> int:
        return 0x00

    def read_range(self, start: int, length: int) -> bytes:
        self._read_calls += 1
        if self.on_read is not None:
            self.on_read(start, length, self._read_calls)
        return bytes(self.mem[start : start + length])

    def erase_4k_guarded(self, addr: int) -> tuple[int, float]:
        assert_erase_address_allowed(addr)
        self._erase_calls += 1
        if self.on_erase is not None:
            self.on_erase(addr, self._erase_calls)
        self.ops.append(("erase", addr))
        self.mem[addr : addr + SPI_SECTOR_SIZE] = b"\xff" * SPI_SECTOR_SIZE
        return 1, 1.0

    def program_64_guarded(self, addr: int, data: bytes) -> tuple[int, float]:
        assert_program_address_allowed(addr, len(data))
        self._program_calls += 1
        if self.on_program is not None:
            self.on_program(addr, self._program_calls)
        self.ops.append(("program", addr))
        for i, b in enumerate(data):
            self.mem[addr + i] &= b
        return 1, 0.5


def _setup_synth(monkeypatch, synthetic_vl103_rom: bytes) -> bytes:
    target = bytearray(synthetic_vl103_rom)
    target[0x7000] = 0x22
    patch_vl103_crc(target)
    target_bytes = bytes(target)
    monkeypatch.setattr(usb_spi, "STOCK_VL103_SHA256", hashlib.sha256(synthetic_vl103_rom).hexdigest())
    monkeypatch.setattr(usb_spi, "STOCK_VL103_CRC16_USB", int.from_bytes(synthetic_vl103_rom[-2:], "little"))
    monkeypatch.setattr(usb_spi, "_build_approved_targets", lambda _stock: {"v7-sf-hpd2": target_bytes})
    return target_bytes


def _fw1_ops(spi: ScriptedSpiFlash) -> list[tuple[str, int]]:
    return [(op, addr) for op, addr in spi.ops if VL103_FW1_START <= addr < VL103_FW1_END]


def _fw2_ops(spi: ScriptedSpiFlash) -> list[tuple[str, int]]:
    return [(op, addr) for op, addr in spi.ops if VL103_FW2_START <= addr < VL103_FW2_END]


# =====================================================================
# GROUP A: Transactional checkpoint failures between independent stages
# =====================================================================


def test_group_a_log_failure_before_any_change_and_before_fw2(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    # A1: Log failure before any change (validation entry)
    monkeypatch.setattr(
        usb_spi,
        "_persist_report_atomic",
        lambda _p, _r: (_ for _ in ()).throw(OSError("Disk full at validation")),
    )
    spi1 = ScriptedSpiFlash(synthetic_spi_512k)
    with pytest.raises(SafetyViolationError, match="mandatory --log checkpoint"):
        flash_vl103_guarded(
            spi1, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=tmp_path / "a1.json"
        )
    assert spi1.ops == []
    assert bytes(spi1.mem) == synthetic_spi_512k

    # A2: Log failure immediately before first FW2 write
    def fail_before_fw2(path: Path, rep: dict) -> None:
        if rep.get("final_known_state") == "fw2_write_in_progress_uncertain_fw1_unmodified":
            raise OSError("Disk full before FW2")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_before_fw2)
    log2 = tmp_path / "a2.json"
    spi2 = ScriptedSpiFlash(synthetic_spi_512k)
    with pytest.raises(SafetyViolationError, match="stage2_fw2_stock_mirror"):
        flash_vl103_guarded(
            spi2, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log2
        )
    assert spi2.ops == []
    assert bytes(spi2.mem) == synthetic_spi_512k
    saved2 = json.loads(log2.read_text(encoding="utf-8"))
    assert saved2["status"] == "failed"
    assert saved2["failed_stage"] == "stage2_fw2_stock_mirror"
    assert saved2["final_known_state"] == "unmodified_before_write"
    assert saved2["destructive_write_started"] is False


def test_group_a_fw2_verified_then_checkpoint_fails_before_fw1_preserves_fw1(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    """Core Group A regression: FW2 written & verified, disk fails before FW1 -> ZERO ops on FW1."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    for mode in ("transient_pre_fw1", "permanent_from_pre_fw1"):
        blocked = {"armed": False}

        def failing_atomic(path: Path, rep: dict, _mode=mode, _blocked=blocked) -> None:
            if rep.get("final_known_state") == "fw1_write_in_progress_uncertain_fw2_stock_present":
                _blocked["armed"] = True
                raise OSError("Simulated storage failure before FW1")
            if _mode == "permanent_from_pre_fw1" and _blocked["armed"]:
                raise OSError("Simulated permanent storage failure")
            real_atomic(path, rep)

        monkeypatch.setattr(usb_spi, "_persist_report_atomic", failing_atomic)
        log_file = tmp_path / f"a3_{mode}.json"
        spi = ScriptedSpiFlash(synthetic_spi_512k)
        with pytest.raises(SafetyViolationError, match="stage3_fw1_flash"):
            flash_vl103_guarded(
                spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_file
            )

        assert _fw2_ops(spi) != []
        assert _fw1_ops(spi) == []  # ZERO erase/program ops on FW1!
        assert spi.mem[:VL822_REGION_END] == synthetic_spi_512k[:VL822_REGION_END]
        assert spi.mem[VL103_FW1_START:VL103_FW1_END] == synthetic_vl103_rom
        assert spi.mem[VL103_FW2_START:VL103_FW2_END] == synthetic_vl103_rom
        assert spi.mem[VL103_FW2_END:] == b"\xff" * (SPI_FLASH_SIZE - VL103_FW2_END)

        assert list(tmp_path.glob("*.tmp")) == []
        saved = json.loads(log_file.read_text(encoding="utf-8"))
        assert saved["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
        assert saved["final_known_state"] != "unmodified_before_write"
        assert saved["last_completed_stage"] == "stage2_fw2_stock_mirror"
        assert saved["last_verified_region"] == "fw2_28000_2ffff_stock"
        assert saved["final_audit_status"] == "pending"
        if mode == "transient_pre_fw1":
            assert saved["status"] == "failed"
            assert saved["failed_stage"] == "stage3_fw1_flash"
            assert saved["finished_at_utc"] is not None
        else:
            assert saved["status"] == "in_progress"


def test_group_a_existing_fw2_still_requires_mandatory_checkpoint_before_fw1(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    """A4: When FW2 is ALREADY stock before run, pre-FW1 checkpoint is still mandatory."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    spi_with_fw2 = bytearray(synthetic_spi_512k)
    spi_with_fw2[VL103_FW2_START:VL103_FW2_END] = synthetic_vl103_rom

    def fail_before_fw1(path: Path, rep: dict) -> None:
        if rep.get("final_known_state") == "fw1_write_in_progress_uncertain_fw2_stock_present":
            raise OSError("Simulated storage failure before FW1")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_before_fw1)
    log_file = tmp_path / "a4_existing_fw2.json"
    spi = ScriptedSpiFlash(bytes(spi_with_fw2))
    with pytest.raises(SafetyViolationError, match="stage3_fw1_flash"):
        flash_vl103_guarded(
            spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_file
        )
    assert spi.ops == []
    assert bytes(spi.mem) == bytes(spi_with_fw2)
    saved = json.loads(log_file.read_text(encoding="utf-8"))
    assert saved["status"] == "failed"
    assert saved["failed_stage"] == "stage3_fw1_flash"
    assert saved["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
    assert saved["destructive_write_started"] is False


def test_group_a_restore_fw1_then_checkpoint_fails_before_optional_fw2_clear(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    """A5: During restore --clear-fw2, checkpoint failure before stage3b preserves FW1 and FW2."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    live = bytearray(synthetic_spi_512k)
    live[VL103_FW1_START:VL103_FW1_END] = target_bytes
    live[VL103_FW2_START:VL103_FW2_END] = synthetic_vl103_rom

    def fail_before_fw2_clear(path: Path, rep: dict) -> None:
        if rep.get("final_known_state") == "fw1_stock_written_fw2_clear_in_progress_uncertain":
            raise OSError("Simulated disk failure before stage3b FW2 clear")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_before_fw2_clear)
    log_file = tmp_path / "a5_restore.json"
    spi = ScriptedSpiFlash(bytes(live))
    with pytest.raises(SafetyViolationError, match="stage3b_fw2_clear"):
        flash_vl103_guarded(
            spi,
            synthetic_spi_512k,
            synthetic_vl103_rom,
            acknowledge_brick_risk=True,
            is_stock_restore=True,
            clear_fw2_on_stock=True,
            log_path=log_file,
        )
    assert _fw1_ops(spi) != []
    assert _fw2_ops(spi) == []
    assert spi.mem[VL103_FW1_START:VL103_FW1_END] == synthetic_vl103_rom
    assert spi.mem[VL103_FW2_START:VL103_FW2_END] == synthetic_vl103_rom
    saved = json.loads(log_file.read_text(encoding="utf-8"))
    assert saved["status"] == "failed"
    assert saved["failed_stage"] == "stage3b_fw2_clear"
    assert saved["final_known_state"] == "fw1_stock_verified_fw2_preserved"


def test_group_a_transient_non_mandatory_rollback_audit_and_no_log_modes(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    # A6: Transient failure on non-mandatory post-FW2 checkpoint, then mandatory pre-FW1 succeeds
    fired = {"once": False}

    def transient_post_fw2(path: Path, rep: dict) -> None:
        if not fired["once"] and rep.get("final_known_state") == "fw2_stock_verified_fw1_unchanged":
            fired["once"] = True
            raise OSError("Transient EBUSY after FW2")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", transient_post_fw2)
    log_a6 = tmp_path / "a6_transient.json"
    rep_a6 = flash_vl103_guarded(
        ScriptedSpiFlash(synthetic_spi_512k),
        synthetic_spi_512k,
        target_bytes,
        acknowledge_brick_risk=True,
        log_path=log_a6,
    )
    assert rep_a6["status"] == "succeeded"
    assert len(rep_a6["logging_errors"]) == 1
    assert "Transient EBUSY" in rep_a6["logging_errors"][0]["error"]

    # A8: Permanent disk failure during necessary emergency rollback MUST NOT block rollback!
    rb_disk_dead = {"dead": False}

    def fail_during_rollback(path: Path, rep: dict) -> None:
        if rep.get("rollback_attempted"):
            rb_disk_dead["dead"] = True
        if rb_disk_dead["dead"]:
            raise OSError("Disk offline during emergency rollback")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_during_rollback)
    fw1_failed = {"once": False}

    def fail_fw1_once(addr: int, _n: int) -> None:
        if addr == VL103_FW1_START and not fw1_failed["once"]:
            fw1_failed["once"] = True
            raise RuntimeError("Simulated USB error mid-FW1")

    spi_a8 = ScriptedSpiFlash(synthetic_spi_512k, on_program=fail_fw1_once)
    log_a8 = tmp_path / "a8_rollback_disk_fail.json"
    with pytest.raises(RuntimeError, match="Simulated USB error mid-FW1"):
        flash_vl103_guarded(
            spi_a8, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_a8
        )
    assert spi_a8.mem[VL103_FW1_START:VL103_FW1_END] == synthetic_vl103_rom
    assert spi_a8.mem[VL103_FW2_START:VL103_FW2_END] == synthetic_vl103_rom
    saved_a8 = json.loads(log_a8.read_text(encoding="utf-8"))
    assert saved_a8["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"

    # A9: Disk failure during final audit / finally after FW1 written
    def fail_at_final(path: Path, rep: dict) -> None:
        if rep.get("status") == "succeeded" or rep.get("final_known_state") == "fw1_written_pending_final_audit":
            raise OSError("Disk full at final audit")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_at_final)
    log_a9 = tmp_path / "a9_audit_log_fail.json"
    rep_a9 = flash_vl103_guarded(
        ScriptedSpiFlash(synthetic_spi_512k),
        synthetic_spi_512k,
        target_bytes,
        acknowledge_brick_risk=True,
        log_path=log_a9,
    )
    assert rep_a9["status"] == "succeeded"
    assert rep_a9["final_audit_status"] == "passed"
    assert len(rep_a9["logging_errors"]) >= 1

    # A10: Operation without --log creates zero files
    no_log_dir = tmp_path / "no_log_dir"
    no_log_dir.mkdir()
    monkeypatch.setattr(
        usb_spi,
        "_persist_report_atomic",
        lambda _p, _r: (_ for _ in ()).throw(AssertionError("Must not write log when log_path=None")),
    )
    rep_a10 = flash_vl103_guarded(
        ScriptedSpiFlash(synthetic_spi_512k),
        synthetic_spi_512k,
        target_bytes,
        acknowledge_brick_risk=True,
        log_path=None,
    )
    assert rep_a10["status"] == "succeeded"
    assert list(no_log_dir.iterdir()) == []


# =====================================================================
# GROUP B: Explicit KeyboardInterrupt handling across every stage
# =====================================================================


def test_group_b_keyboard_interrupt_cli_init_returns_130_and_logs(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    backup_file = tmp_path / "stock.bin"
    image_file = tmp_path / "target.bin"
    backup_file.write_bytes(synthetic_spi_512k)
    image_file.write_bytes(_setup_synth(monkeypatch, synthetic_vl103_rom))

    monkeypatch.setattr(
        cli, "discover_billboard_device", lambda: (_ for _ in ()).throw(KeyboardInterrupt())
    )
    log_file = tmp_path / "cli_kbd.json"
    rc = cli.main(
        [
            "flash",
            "--backup",
            str(backup_file),
            "--image",
            str(image_file),
            "--log",
            str(log_file),
            "--i-understand-brick-risk",
        ]
    )
    assert rc == 130
    saved = json.loads(log_file.read_text(encoding="utf-8"))
    assert saved["status"] == "interrupted"
    assert saved["interruption_type"] == "KeyboardInterrupt"
    assert saved["failed_stage"] == "cli_init_winusb_open"
    assert saved["original_error"] == "KeyboardInterrupt"
    assert saved["final_known_state"] == "unmodified_before_write"
    assert saved["finished_at_utc"] is not None


def test_group_b_keyboard_interrupt_across_all_flash_and_restore_stages(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)

    # B2: Preflight
    log_b2 = tmp_path / "b2_preflight.json"
    spi_b2 = ScriptedSpiFlash(
        synthetic_spi_512k, on_jedec=lambda _n: (_ for _ in ()).throw(KeyboardInterrupt())
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b2, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b2
        )
    r_b2 = json.loads(log_b2.read_text(encoding="utf-8"))
    assert r_b2["status"] == "interrupted"
    assert r_b2["failed_stage"] == "stage1_preflight"
    assert r_b2["original_error"] == "KeyboardInterrupt"
    assert r_b2["interruption_type"] == "KeyboardInterrupt"
    assert r_b2["final_known_state"] == "unmodified_before_write"
    assert r_b2["finished_at_utc"] is not None
    assert spi_b2.ops == []

    # B3: During FW2 programming
    log_b3 = tmp_path / "b3_fw2_prog.json"
    spi_b3 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_program=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x28040 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b3, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b3
        )
    r_b3 = json.loads(log_b3.read_text(encoding="utf-8"))
    assert r_b3["status"] == "interrupted"
    assert r_b3["failed_stage"] == "stage2_fw2_stock_mirror"
    assert r_b3["original_error"] == "KeyboardInterrupt"
    assert r_b3["final_known_state"] == "fw2_write_in_progress_uncertain_fw1_unmodified"
    assert r_b3["rollback_attempted"] is False
    assert _fw1_ops(spi_b3) == []

    # B4: During FW2 verification readback
    log_b4 = tmp_path / "b4_fw2_verify.json"
    spi_b4 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_read=lambda start, length, _n: (_ for _ in ()).throw(KeyboardInterrupt())
        if (start == VL103_FW2_START and length == VL103_IMAGE_SIZE)
        else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b4, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b4
        )
    r_b4 = json.loads(log_b4.read_text(encoding="utf-8"))
    assert r_b4["status"] == "interrupted"
    assert r_b4["failed_stage"] == "stage2_fw2_stock_mirror"
    assert r_b4["last_completed_stage"] == "stage1_preflight"
    assert r_b4["final_known_state"] == "fw2_write_in_progress_uncertain_fw1_unmodified"
    assert _fw1_ops(spi_b4) == []

    # B5: During FW1 programming (MUST NOT start automatic rollback on Ctrl+C)
    log_b5 = tmp_path / "b5_fw1_prog.json"
    spi_b5 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_program=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x20040 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b5, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b5
        )
    r_b5 = json.loads(log_b5.read_text(encoding="utf-8"))
    assert r_b5["status"] == "interrupted"
    assert r_b5["failed_stage"] == "stage3_fw1_flash"
    assert r_b5["original_error"] == "KeyboardInterrupt"
    assert r_b5["rollback_attempted"] is False
    assert r_b5["rollback_succeeded"] is None
    assert r_b5["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"
    assert r_b5["final_audit_status"] == "pending"
    assert r_b5["finished_at_utc"] is not None

    # B6: During FW1 verification readback
    log_b6 = tmp_path / "b6_fw1_verify.json"
    spi_b6 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_read=lambda start, length, _n: (_ for _ in ()).throw(KeyboardInterrupt())
        if (start == VL103_FW1_START and length == VL103_IMAGE_SIZE)
        else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b6, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b6
        )
    r_b6 = json.loads(log_b6.read_text(encoding="utf-8"))
    assert r_b6["status"] == "interrupted"
    assert r_b6["failed_stage"] == "stage3_fw1_flash"
    assert r_b6["last_completed_stage"] == "stage2_fw2_stock_mirror"
    assert r_b6["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"
    assert r_b6["rollback_attempted"] is False

    # B7: During restore (FW1)
    log_b7 = tmp_path / "b7_restore.json"
    spi_b7 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_program=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x20040 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b7,
            synthetic_spi_512k,
            synthetic_vl103_rom,
            acknowledge_brick_risk=True,
            is_stock_restore=True,
            log_path=log_b7,
        )
    r_b7 = json.loads(log_b7.read_text(encoding="utf-8"))
    assert r_b7["status"] == "interrupted"
    assert r_b7["failed_stage"] == "stage3_fw1_flash"
    assert r_b7["final_known_state"] == "fw1_restore_in_progress_uncertain"

    # B8: During optional FW2 clear
    log_b8 = tmp_path / "b8_fw2_clear.json"
    spi_b8 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_erase=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x29000 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b8,
            synthetic_spi_512k,
            synthetic_vl103_rom,
            acknowledge_brick_risk=True,
            is_stock_restore=True,
            clear_fw2_on_stock=True,
            log_path=log_b8,
        )
    r_b8 = json.loads(log_b8.read_text(encoding="utf-8"))
    assert r_b8["status"] == "interrupted"
    assert r_b8["failed_stage"] == "stage3b_fw2_clear"
    assert r_b8["last_completed_stage"] == "stage3_fw1_flash"
    assert r_b8["final_known_state"] == "fw1_stock_written_fw2_clear_in_progress_uncertain"

    # B9: During emergency rollback after prior Stage 3 error
    log_b9 = tmp_path / "b9_rollback_kbd.json"
    fw1_hits = {"n": 0}

    def fail_then_kbd(addr: int, _n: int) -> None:
        if addr == VL103_FW1_START:
            fw1_hits["n"] += 1
            if fw1_hits["n"] == 1:
                raise RuntimeError("Primary USB drop in FW1")
            if fw1_hits["n"] == 2:
                raise KeyboardInterrupt("Ctrl+C during rollback")

    spi_b9 = ScriptedSpiFlash(synthetic_spi_512k, on_program=fail_then_kbd)
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b9, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b9
        )
    r_b9 = json.loads(log_b9.read_text(encoding="utf-8"))
    assert r_b9["status"] == "interrupted"
    assert r_b9["failed_stage"] == "stage3_fw1_flash"
    assert "Primary USB drop in FW1" in r_b9["original_error"]
    assert r_b9["rollback_attempted"] is True
    assert r_b9["rollback_succeeded"] is False
    assert "KeyboardInterrupt" in r_b9["secondary_rollback_error"]
    assert r_b9["interruption_type"] == "KeyboardInterrupt"
    assert r_b9["final_known_state"] == "fw1_uncertain_rollback_interrupted_fw2_stock_present"

    # B10: During Stage 4 final audit
    log_b10 = tmp_path / "b10_audit_kbd.json"
    full_reads = {"n": 0}

    def kbd_on_second_full_read(start: int, length: int, _n: int) -> None:
        if start == 0 and length == SPI_FLASH_SIZE:
            full_reads["n"] += 1
            if full_reads["n"] == 2:
                raise KeyboardInterrupt()

    spi_b10 = ScriptedSpiFlash(synthetic_spi_512k, on_read=kbd_on_second_full_read)
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b10, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b10
        )
    r_b10 = json.loads(log_b10.read_text(encoding="utf-8"))
    assert r_b10["status"] == "interrupted"
    assert r_b10["failed_stage"] == "stage4_full_512k_audit"
    assert r_b10["final_audit_status"] == "pending"
    assert r_b10["final_known_state"] == "fw1_written_pending_final_audit"


def test_group_b_keyboard_interrupt_with_log_failure_and_without_log_and_system_exit(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    # B11: KeyboardInterrupt during FW1 combined with disk failure in finally
    def fail_on_finished(path: Path, rep: dict) -> None:
        if rep.get("finished_at_utc") is not None:
            raise OSError("Disk offline during interrupt finalize")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_on_finished)
    log_b11 = tmp_path / "b11_kbd_disk_fail.json"
    spi_b11 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_program=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x20040 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b11, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_b11
        )
    assert list(tmp_path.glob("*.tmp")) == []
    preserved = json.loads(log_b11.read_text(encoding="utf-8"))
    assert preserved["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"

    # B12: KeyboardInterrupt without --log
    monkeypatch.setattr(usb_spi, "_persist_report_atomic", real_atomic)
    spi_b12 = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_program=lambda addr, _n: (_ for _ in ()).throw(KeyboardInterrupt()) if addr == 0x20040 else None,
    )
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi_b12, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=None
        )

    # Control-flow integrity: SystemExit must NOT be caught as KeyboardInterrupt
    log_se = tmp_path / "system_exit.json"
    spi_se = ScriptedSpiFlash(
        synthetic_spi_512k,
        on_jedec=lambda _n: (_ for _ in ()).throw(SystemExit(42)),
    )
    with pytest.raises(SystemExit) as se_info:
        flash_vl103_guarded(
            spi_se, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_se
        )
    assert se_info.value.code == 42
    r_se = json.loads(log_se.read_text(encoding="utf-8"))
    assert r_se["interruption_type"] is None


# =====================================================================
# GROUP C: Combined subprocess tests (disk failure + abrupt os._exit)
# =====================================================================


def test_group_c_combined_subprocess_checkpoint_failure_and_abrupt_exit(tmp_path: Path):
    """Run isolated virtual-SPI subprocesses recording exact simulator ops to disk."""
    # C1: Subprocess hits permanent disk failure right before FW1 -> aborts with ZERO FW1 ops
    log_c1 = tmp_path / "c1_log.json"
    ops_c1 = tmp_path / "c1_ops.json"
    script_c1 = f"""
import hashlib, json, sys
from pathlib import Path
from oh102_sw2 import usb_spi
from oh102_sw2.constants import EXPECTED_JEDEC_P25Q40H, SPI_FLASH_SIZE, SPI_SECTOR_SIZE, VL103_FW1_START, VL103_FW1_END, VL103_IMAGE_SIZE
from oh102_sw2.crc import patch_vl103_crc

rom = bytearray(b"\\xff" * VL103_IMAGE_SIZE)
rom[0x0000:0x7000] = b"\\x00" * 0x7000
patch_vl103_crc(rom)
stock = bytes(rom)
target = bytearray(stock); target[0x7000] = 0x22; patch_vl103_crc(target)
target_bytes = bytes(target)
spi_img = bytearray(b"\\xff" * SPI_FLASH_SIZE)
spi_img[0:16] = b"SYNTH_VL822_HDR!"
spi_img[VL103_FW1_START:VL103_FW1_END] = stock

usb_spi.STOCK_VL103_SHA256 = hashlib.sha256(stock).hexdigest()
usb_spi.STOCK_VL103_CRC16_USB = int.from_bytes(stock[-2:], "little")
usb_spi._build_approved_targets = lambda _s: {{"v7-sf-hpd2": target_bytes}}

real_atomic = usb_spi._persist_report_atomic
dead = {{"v": False}}
def fail_pre_fw1(path, rep):
    if rep.get("final_known_state") == "fw1_write_in_progress_uncertain_fw2_stock_present":
        dead["v"] = True
    if dead["v"]:
        raise OSError("Simulated storage failure before FW1")
    real_atomic(path, rep)
usb_spi._persist_report_atomic = fail_pre_fw1

ops_log = []
class TracingVirtualSpi:
    def __init__(self, initial): self.mem = bytearray(initial)
    def read_jedec(self): return EXPECTED_JEDEC_P25Q40H + b"\\x85"
    def read_sr1(self): return 0x00
    def read_sr2(self): return 0x00
    def read_range(self, s, l): return bytes(self.mem[s:s+l])
    def erase_4k_guarded(self, addr):
        usb_spi.assert_erase_address_allowed(addr)
        ops_log.append(["erase", addr])
        self.mem[addr:addr+SPI_SECTOR_SIZE] = b"\\xff" * SPI_SECTOR_SIZE
        return 1, 1.0
    def program_64_guarded(self, addr, data):
        usb_spi.assert_program_address_allowed(addr, len(data))
        ops_log.append(["program", addr])
        for i, b in enumerate(data): self.mem[addr+i] &= b
        return 1, 0.5

spi = TracingVirtualSpi(bytes(spi_img))
try:
    usb_spi.flash_vl103_guarded(spi, bytes(spi_img), target_bytes, acknowledge_brick_risk=True, log_path=Path({str(log_c1)!r}))
    rc = 0
except usb_spi.SafetyViolationError:
    rc = 2
finally:
    Path({str(ops_c1)!r}).write_text(json.dumps({{
        "ops": ops_log,
        "fw1_unchanged": bytes(spi.mem[VL103_FW1_START:VL103_FW1_END]) == stock,
        "fw2_is_stock": bytes(spi.mem[0x28000:0x30000]) == stock,
    }}), encoding="utf-8")
sys.exit(rc)
"""
    p1 = subprocess.run([sys.executable, "-c", script_c1], capture_output=True, text=True)
    assert p1.returncode == 2
    trace1 = json.loads(ops_c1.read_text(encoding="utf-8"))
    assert trace1["fw1_unchanged"] is True
    assert trace1["fw2_is_stock"] is True
    assert [op for op in trace1["ops"] if 0x20000 <= op[1] < 0x28000] == []
    assert list(tmp_path.glob("*.tmp")) == []
    cp1 = json.loads(log_c1.read_text(encoding="utf-8"))
    assert cp1["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
    assert cp1["checkpoint_sequence"] >= 1

    # C2: Abrupt os._exit(99) mid-FW1 AFTER mandatory pre-FW1 checkpoint succeeded (skipping finally)
    log_c2 = tmp_path / "c2_log.json"
    ops_c2 = tmp_path / "c2_ops.jsonl"
    script_c2 = f"""
import hashlib, json, os
from pathlib import Path
from oh102_sw2 import usb_spi
from oh102_sw2.constants import EXPECTED_JEDEC_P25Q40H, SPI_FLASH_SIZE, SPI_SECTOR_SIZE, VL103_FW1_START, VL103_FW1_END, VL103_IMAGE_SIZE
from oh102_sw2.crc import patch_vl103_crc

rom = bytearray(b"\\xff" * VL103_IMAGE_SIZE)
rom[0x0000:0x7000] = b"\\x00" * 0x7000
patch_vl103_crc(rom)
stock = bytes(rom)
target = bytearray(stock); target[0x7000] = 0x22; patch_vl103_crc(target)
target_bytes = bytes(target)
spi_img = bytearray(b"\\xff" * SPI_FLASH_SIZE)
spi_img[0:16] = b"SYNTH_VL822_HDR!"
spi_img[VL103_FW1_START:VL103_FW1_END] = stock

usb_spi.STOCK_VL103_SHA256 = hashlib.sha256(stock).hexdigest()
usb_spi.STOCK_VL103_CRC16_USB = int.from_bytes(stock[-2:], "little")
usb_spi._build_approved_targets = lambda _s: {{"v7-sf-hpd2": target_bytes}}

ops_fh = open({str(ops_c2)!r}, "w", encoding="utf-8")
class CrashingTracingSpi:
    def __init__(self, initial): self.mem = bytearray(initial)
    def read_jedec(self): return EXPECTED_JEDEC_P25Q40H + b"\\x85"
    def read_sr1(self): return 0x00
    def read_sr2(self): return 0x00
    def read_range(self, s, l): return bytes(self.mem[s:s+l])
    def erase_4k_guarded(self, addr):
        usb_spi.assert_erase_address_allowed(addr)
        ops_fh.write(json.dumps(["erase", addr]) + "\\n"); ops_fh.flush()
        self.mem[addr:addr+SPI_SECTOR_SIZE] = b"\\xff" * SPI_SECTOR_SIZE
        return 1, 1.0
    def program_64_guarded(self, addr, data):
        usb_spi.assert_program_address_allowed(addr, len(data))
        ops_fh.write(json.dumps(["program", addr]) + "\\n"); ops_fh.flush()
        if addr == 0x20040:
            os._exit(99)
        for i, b in enumerate(data): self.mem[addr+i] &= b
        return 1, 0.5

usb_spi.flash_vl103_guarded(CrashingTracingSpi(bytes(spi_img)), bytes(spi_img), target_bytes, acknowledge_brick_risk=True, log_path=Path({str(log_c2)!r}))
"""
    p2 = subprocess.run([sys.executable, "-c", script_c2], capture_output=True, text=True)
    assert p2.returncode == 99
    assert list(tmp_path.glob("*.tmp")) == []
    recorded_ops = [json.loads(line) for line in ops_c2.read_text(encoding="utf-8").splitlines() if line]
    assert ["program", 0x20040] in recorded_ops
    cp2 = json.loads(log_c2.read_text(encoding="utf-8"))
    assert cp2["status"] == "in_progress"
    assert cp2["finished_at_utc"] is None
    assert cp2["active_stage"] == "stage3_fw1_flash"
    assert cp2["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"
    assert cp2["last_completed_stage"] == "stage2_fw2_stock_mirror"
    assert cp2["checkpoint_sequence"] >= 5
    assert cp2["tool_version"] == __version__
