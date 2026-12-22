"""v0.1.4 regression suite: Codex independent audit scenarios, checkpoint interruptions,
combined failures, fine-grained atomicity, and isolated CLI subprocess exit-code tests.
All tests run exclusively on synthetic in-memory SPI transports.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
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
    VL103_IMAGE_SIZE,
)
from oh102_sw2.crc import patch_vl103_crc
from oh102_sw2.usb_spi import SafetyViolationError, flash_vl103_guarded
from test_usb_spi_guards import FakeSpiFlash


def _setup_synth(monkeypatch, synthetic_vl103_rom: bytes) -> bytes:
    target = bytearray(synthetic_vl103_rom)
    target[0x7000] = 0x22
    patch_vl103_crc(target)
    target_bytes = bytes(target)
    monkeypatch.setattr(usb_spi, "STOCK_VL103_SHA256", hashlib.sha256(synthetic_vl103_rom).hexdigest())
    monkeypatch.setattr(usb_spi, "STOCK_VL103_CRC16_USB", int.from_bytes(synthetic_vl103_rom[-2:], "little"))
    monkeypatch.setattr(usb_spi, "_build_approved_targets", lambda _stock: {"v7-sf-hpd2": target_bytes})
    return target_bytes


# =====================================================================
# CODEX AUDIT SCENARIOS (4 scenarios per repo = 8/8 across both repos)
# =====================================================================


@pytest.mark.parametrize("case", ["mandatory_io", "optional_kbd", "restore_kbd", "fw1_program_kbd"])
def test_codex_audit_checkpoint_scenarios(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes, case: str
):
    """Permanent public regression port of all four independent Codex v0.1.3 audit cases."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    restore = case == "restore_kbd"
    if restore:
        initial = (
            synthetic_spi_512k[:VL103_FW1_START]
            + target_bytes
            + synthetic_vl103_rom
            + synthetic_spi_512k[VL103_FW2_END:]
        )
    else:
        initial = synthetic_spi_512k

    sim = FakeSpiFlash(initial)
    orig_program = sim.program_64_guarded

    def patched_program(addr: int, data: bytes):
        orig_program(addr, data)
        if case == "fw1_program_kbd" and addr == 0x20040:
            raise KeyboardInterrupt()

    sim.program_64_guarded = patched_program  # type: ignore[method-assign]
    injected: list[str] = []

    def intercepted_persist(path: Path, report: dict) -> None:
        state = report["final_known_state"]
        if not injected:
            if case == "mandatory_io" and state.startswith("fw1_write_in_progress"):
                injected.append(state)
                raise OSError("simulated storage failure before FW1")
            if case == "optional_kbd" and state == "fw2_stock_verified_fw1_unchanged":
                injected.append(state)
                raise KeyboardInterrupt()
            if restore and report["last_completed_stage"] == "stage3_fw1_flash":
                injected.append(state)
                raise KeyboardInterrupt()
        real_atomic(path, report)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", intercepted_persist)
    log_path = tmp_path / f"codex_{case}.json"

    caught: BaseException | None = None
    try:
        flash_vl103_guarded(
            sim,
            synthetic_spi_512k,
            synthetic_vl103_rom if restore else target_bytes,
            acknowledge_brick_risk=True,
            is_stock_restore=restore,
            clear_fw2_on_stock=restore,
            log_path=log_path,
        )
    except (Exception, KeyboardInterrupt) as exc:
        caught = exc

    saved = json.loads(log_path.read_text(encoding="utf-8"))
    fw1 = bytes(sim.mem[VL103_FW1_START:VL103_FW1_END])
    fw2 = bytes(sim.mem[VL103_FW2_START:VL103_FW2_END])
    fw1_diff = sum(a != b for a, b in zip(fw1, initial[VL103_FW1_START:VL103_FW1_END]))

    assert list(tmp_path.glob("*.tmp")) == []
    assert saved["status"] != "succeeded"

    if case == "mandatory_io":
        assert injected == ["fw1_write_in_progress_uncertain_fw2_stock_present"]
        assert isinstance(caught, SafetyViolationError)
        assert fw1_diff == 0
        assert fw2 == synthetic_vl103_rom
        assert [op for op in sim.ops if VL103_FW1_START <= op[1] < VL103_FW1_END] == []
        assert saved["status"] == "failed"
        assert saved["failed_stage"] == "stage3_fw1_flash"
        assert saved["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
    elif case == "optional_kbd":
        assert injected == ["fw2_stock_verified_fw1_unchanged"]
        assert isinstance(caught, KeyboardInterrupt)
        assert fw1_diff == 0
        assert fw2 == synthetic_vl103_rom
        assert [op for op in sim.ops if VL103_FW1_START <= op[1] < VL103_FW1_END] == []
        assert saved["status"] == "interrupted"
        assert saved["interruption_type"] == "KeyboardInterrupt"
        assert saved["failed_stage"] == "stage2_fw2_stock_mirror"
        assert saved["last_completed_stage"] == "stage2_fw2_stock_mirror"
        assert saved["last_verified_region"] == "fw2_28000_2ffff_stock"
        assert saved["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
        assert saved["rollback_attempted"] is False
    elif case == "restore_kbd":
        assert injected == ["fw1_stock_verified_fw2_preserved"]
        assert isinstance(caught, KeyboardInterrupt)
        assert fw1 == synthetic_vl103_rom
        assert fw2 == synthetic_vl103_rom
        assert [op for op in sim.ops if VL103_FW2_START <= op[1] < VL103_FW2_END] == []
        assert saved["status"] == "interrupted"
        assert saved["interruption_type"] == "KeyboardInterrupt"
        assert saved["failed_stage"] == "stage3_fw1_flash"
        assert saved["last_completed_stage"] == "stage3_fw1_flash"
        assert saved["last_verified_region"] == "fw1_20000_27fff_stock"
        assert saved["final_known_state"] == "fw1_stock_verified_fw2_preserved"
        assert saved["rollback_attempted"] is False
    elif case == "fw1_program_kbd":
        assert isinstance(caught, KeyboardInterrupt)
        assert fw2 == synthetic_vl103_rom
        assert saved["status"] == "interrupted"
        assert saved["failed_stage"] == "stage3_fw1_flash"
        assert saved["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"
        assert saved["rollback_attempted"] is False


# =====================================================================
# GROUP A: KeyboardInterrupt at EVERY checkpoint boundary
# =====================================================================


@pytest.mark.parametrize(
    ("trigger_stage", "trigger_state", "is_restore", "clear_fw2", "expect_fw1_ops", "expect_fw2_ops"),
    [
        ("validation", "unmodified_before_write", False, False, False, False),
        ("stage1_preflight", "unmodified_before_write", False, False, False, False),
        ("stage2_fw2_stock_mirror", "fw2_write_in_progress_uncertain_fw1_unmodified", False, False, False, False),
        ("stage2_fw2_stock_mirror", "fw2_stock_verified_fw1_unchanged", False, False, False, True),
        ("stage3_fw1_flash", "fw1_write_in_progress_uncertain_fw2_stock_present", False, False, False, True),
        ("stage3_fw1_flash", "fw1_written_pending_final_audit", False, False, True, True),
        ("stage3b_fw2_clear", "fw1_stock_written_fw2_clear_in_progress_uncertain", True, True, True, False),
        ("stage3b_fw2_clear", "fw1_stock_and_fw2_cleared_pending_final_audit", True, True, True, True),
    ],
)
def test_group_a_keyboard_interrupt_at_every_checkpoint_boundary(
    monkeypatch,
    tmp_path: Path,
    synthetic_spi_512k: bytes,
    synthetic_vl103_rom: bytes,
    trigger_stage: str,
    trigger_state: str,
    is_restore: bool,
    clear_fw2: bool,
    expect_fw1_ops: bool,
    expect_fw2_ops: bool,
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic
    fired = {"done": False}

    def interrupt_at_checkpoint(path: Path, rep: dict) -> None:
        if (
            not fired["done"]
            and rep.get("active_stage") == trigger_stage
            and rep.get("final_known_state") == trigger_state
        ):
            fired["done"] = True
            raise KeyboardInterrupt()
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", interrupt_at_checkpoint)
    initial = (
        synthetic_spi_512k[:VL103_FW1_START]
        + target_bytes
        + synthetic_vl103_rom
        + synthetic_spi_512k[VL103_FW2_END:]
        if is_restore
        else synthetic_spi_512k
    )
    spi = FakeSpiFlash(initial)
    log_path = tmp_path / f"cp_{trigger_stage}_{trigger_state}.json"

    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi,
            synthetic_spi_512k,
            synthetic_vl103_rom if is_restore else target_bytes,
            acknowledge_brick_risk=True,
            is_stock_restore=is_restore,
            clear_fw2_on_stock=clear_fw2,
            log_path=log_path,
        )

    assert fired["done"] is True
    assert bool([op for op in spi.ops if VL103_FW1_START <= op[1] < VL103_FW1_END]) is expect_fw1_ops
    assert bool([op for op in spi.ops if VL103_FW2_START <= op[1] < VL103_FW2_END]) is expect_fw2_ops
    saved = json.loads(log_path.read_text(encoding="utf-8"))
    assert saved["status"] == "interrupted"
    assert saved["interruption_type"] == "KeyboardInterrupt"
    assert saved["failed_stage"] == trigger_stage
    assert saved["finished_at_utc"] is not None
    assert saved["final_audit_status"] == "pending"


def test_group_a_keyboard_interrupt_during_final_success_persist_preserves_audit_evidence(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    def kbd_on_final_success(path: Path, rep: dict) -> None:
        if rep.get("status") == "succeeded":
            raise KeyboardInterrupt()
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", kbd_on_final_success)
    spi = FakeSpiFlash(synthetic_spi_512k)
    log_path = tmp_path / "final_success_kbd.json"

    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_path
        )
    assert spi.mem[VL103_FW1_START:VL103_FW1_END] == target_bytes
    assert spi.mem[VL103_FW2_START:VL103_FW2_END] == synthetic_vl103_rom
    assert list(tmp_path.glob("*.tmp")) == []
    preserved = json.loads(log_path.read_text(encoding="utf-8"))
    assert preserved["status"] == "interrupted"
    assert preserved["failed_stage"] == "finalize"
    assert preserved["final_audit_status"] == "passed"
    assert preserved["hardware_operation_completed"] is True
    assert preserved["telemetry_interrupted"] is True
    assert preserved["final_known_state"] == "fw1_verified_target_and_fw2_stock"


# =====================================================================
# GROUP B: Combined failures (double Ctrl+C, OSError + Ctrl+C, rollback)
# =====================================================================


def test_group_b_combined_failures_double_interrupt_and_rollback_checkpoint_interrupt(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic

    # B1: Second KeyboardInterrupt during finally teardown of first KeyboardInterrupt
    def double_kbd(path: Path, rep: dict) -> None:
        if rep.get("status") == "interrupted" and rep.get("finished_at_utc") is not None:
            raise KeyboardInterrupt("second Ctrl+C during finalize")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", double_kbd)
    spi1 = FakeSpiFlash(synthetic_spi_512k)
    orig_p = spi1.program_64_guarded

    def kbd_in_fw1(addr: int, data: bytes):
        if addr == 0x20040:
            raise KeyboardInterrupt("first Ctrl+C")
        return orig_p(addr, data)

    spi1.program_64_guarded = kbd_in_fw1  # type: ignore[method-assign]
    log1 = tmp_path / "double_kbd.json"
    with pytest.raises(KeyboardInterrupt, match="first Ctrl\\+C"):
        flash_vl103_guarded(
            spi1, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log1
        )
    assert list(tmp_path.glob("*.tmp")) == []
    saved1 = json.loads(log1.read_text(encoding="utf-8"))
    assert saved1["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"

    # B2: KeyboardInterrupt on pre-rollback checkpoint after primary FW1 RuntimeError
    def kbd_at_rollback_cp(path: Path, rep: dict) -> None:
        if rep.get("active_stage") == "stage3_fw1_rollback" and rep.get("finished_at_utc") is None:
            raise KeyboardInterrupt()
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", kbd_at_rollback_cp)
    spi2 = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x20000, fail_program_times=1)
    log2 = tmp_path / "kbd_rollback_cp.json"
    with pytest.raises(KeyboardInterrupt):
        flash_vl103_guarded(
            spi2, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log2
        )
    saved2 = json.loads(log2.read_text(encoding="utf-8"))
    assert saved2["status"] == "interrupted"
    assert saved2["failed_stage"] == "stage3_fw1_flash"
    assert "Simulated USB transfer drop" in saved2["original_error"]
    assert saved2["rollback_attempted"] is True
    assert saved2["rollback_succeeded"] is False
    assert saved2["secondary_rollback_error"] == "KeyboardInterrupt"
    assert saved2["final_known_state"] == "fw1_uncertain_rollback_interrupted_fw2_stock_present"

    # B3: KeyboardInterrupt during finally teardown of a failed rollback -> primary RuntimeError NOT masked
    def kbd_in_finally(path: Path, rep: dict) -> None:
        if rep.get("status") == "failed_rollback_failed":
            raise KeyboardInterrupt("Ctrl+C in finally")
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", kbd_in_finally)
    spi3 = FakeSpiFlash(synthetic_spi_512k, fail_program_at=0x20000, fail_program_times=10)
    log3 = tmp_path / "kbd_failed_rb_finally.json"
    with pytest.raises(RuntimeError, match="Simulated USB transfer drop"):
        flash_vl103_guarded(
            spi3, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log3
        )
    assert list(tmp_path.glob("*.tmp")) == []
    saved3 = json.loads(log3.read_text(encoding="utf-8"))
    assert saved3["final_known_state"] == "fw1_rollback_in_progress_uncertain_fw2_stock_present"


# =====================================================================
# GROUP C: Fine-grained atomicity (fsync, replace, post-replace, seq)
# =====================================================================


def test_group_c_atomic_write_preserves_previous_json_on_fsync_and_replace_errors(
    monkeypatch, tmp_path: Path
):
    log_file = tmp_path / "atomic.json"
    prev_report = {"checkpoint_sequence": 1, "status": "in_progress", "final_known_state": "valid_prev"}
    usb_spi._persist_report_atomic(log_file, prev_report)

    monkeypatch.setattr(os, "fsync", lambda _fd: (_ for _ in ()).throw(OSError("fsync failed")))
    with pytest.raises(OSError, match="fsync failed"):
        usb_spi._persist_report_atomic(log_file, {"checkpoint_sequence": 2, "status": "corrupt"})
    assert json.loads(log_file.read_text(encoding="utf-8")) == prev_report
    assert list(tmp_path.glob("*.tmp")) == []
    monkeypatch.undo()

    monkeypatch.setattr(os, "replace", lambda _s, _d: (_ for _ in ()).throw(OSError("replace failed")))
    with pytest.raises(OSError, match="replace failed"):
        usb_spi._persist_report_atomic(log_file, {"checkpoint_sequence": 2, "status": "corrupt"})
    assert json.loads(log_file.read_text(encoding="utf-8")) == prev_report
    assert list(tmp_path.glob("*.tmp")) == []
    monkeypatch.undo()

    rep = usb_spi.new_flash_report(is_stock_restore=False)
    rep["checkpoint_sequence"] = 3
    monkeypatch.setattr(
        usb_spi, "_persist_report_atomic", lambda _p, _r: (_ for _ in ()).throw(OSError("io fail"))
    )
    ok = usb_spi._persist_report_safely(log_file, rep, stage="test_stage")
    assert ok is False
    assert rep["checkpoint_sequence"] == 3
    assert len(rep["logging_errors"]) == 1


# =====================================================================
# GROUP D: Isolated CLI subprocess exit code 130 on checkpoint Ctrl+C
# =====================================================================


@pytest.mark.parametrize("mode", ["flash_post_fw2", "restore_pre_fw2_clear"])
def test_group_d_cli_subprocess_returns_130_and_preserves_banks_on_checkpoint_interrupt(
    tmp_path: Path, mode: str
):
    log_file = tmp_path / f"cli_{mode}.json"
    trace_file = tmp_path / f"trace_{mode}.json"
    worker = f"""
import hashlib, json, sys
from pathlib import Path
from oh102_sw2 import cli, usb_spi
from oh102_sw2.constants import EXPECTED_JEDEC_P25Q40H, SPI_FLASH_SIZE, SPI_SECTOR_SIZE, VL103_FW1_START, VL103_FW1_END, VL103_FW2_START, VL103_FW2_END, VL103_IMAGE_SIZE
from oh102_sw2.crc import patch_vl103_crc

rom = bytearray(b"\\xff" * VL103_IMAGE_SIZE)
rom[0x0000:0x7000] = b"\\x00" * 0x7000
patch_vl103_crc(rom)
stock = bytes(rom)
target = bytearray(stock); target[0x7000] = 0x22; patch_vl103_crc(target)
target_bytes = bytes(target)

backup = bytearray(b"\\xff" * SPI_FLASH_SIZE)
backup[0:16] = b"SYNTH_VL822_HDR!"
backup[VL103_FW1_START:VL103_FW1_END] = stock
backup_bytes = bytes(backup)

is_restore = {mode == "restore_pre_fw2_clear"!r}
live = bytearray(backup_bytes)
if is_restore:
    live[VL103_FW1_START:VL103_FW1_END] = target_bytes
    live[VL103_FW2_START:VL103_FW2_END] = stock

td = Path({str(tmp_path)!r})
bak_path = td / "stock_{mode}.bin"
img_path = td / "target_{mode}.bin"
bak_path.write_bytes(backup_bytes)
img_path.write_bytes(target_bytes)

usb_spi.STOCK_VL103_SHA256 = hashlib.sha256(stock).hexdigest()
usb_spi.STOCK_VL103_CRC16_USB = int.from_bytes(stock[-2:], "little")
usb_spi._build_approved_targets = lambda _s: {{"v7-sf-hpd2": target_bytes}}

ops = []
class SubSpi:
    def __init__(self, _dev_path): self.mem = live
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read_jedec(self): return EXPECTED_JEDEC_P25Q40H + b"\\x85"
    def read_sr1(self): return 0x00
    def read_sr2(self): return 0x00
    def read_range(self, s, l): return bytes(self.mem[s:s+l])
    def erase_4k_guarded(self, addr):
        usb_spi.assert_erase_address_allowed(addr)
        ops.append(["erase", addr])
        self.mem[addr:addr+SPI_SECTOR_SIZE] = b"\\xff" * SPI_SECTOR_SIZE
        return 1, 1.0
    def program_64_guarded(self, addr, data):
        usb_spi.assert_program_address_allowed(addr, len(data))
        ops.append(["program", addr])
        for i, b in enumerate(data): self.mem[addr+i] &= b
        return 1, 0.5

class DummyDev:
    device_path = "virtual://sim"

cli.discover_billboard_device = lambda: DummyDev()
cli.GuardedWinUsbSpi = SubSpi

real_atomic = usb_spi._persist_report_atomic
fired = {{"n": 0}}
def hook_atomic(path, rep):
    if not fired["n"]:
        if (not is_restore) and rep.get("final_known_state") == "fw2_stock_verified_fw1_unchanged":
            fired["n"] = 1
            raise KeyboardInterrupt()
        if is_restore and rep.get("last_completed_stage") == "stage3_fw1_flash":
            fired["n"] = 1
            raise KeyboardInterrupt()
    real_atomic(path, rep)
usb_spi._persist_report_atomic = hook_atomic
cli._persist_report_atomic = hook_atomic

argv = (
    ["restore", "--backup", str(bak_path), "--clear-fw2", "--log", {str(log_file)!r}, "--i-understand-brick-risk"]
    if is_restore
    else ["flash", "--backup", str(bak_path), "--image", str(img_path), "--log", {str(log_file)!r}, "--i-understand-brick-risk"]
)
rc = cli.main(argv)
Path({str(trace_file)!r}).write_text(json.dumps({{
    "rc": rc,
    "ops": ops,
    "fw1_is_stock": bytes(live[VL103_FW1_START:VL103_FW1_END]) == stock,
    "fw2_is_stock": bytes(live[VL103_FW2_START:VL103_FW2_END]) == stock,
}}), encoding="utf-8")
sys.exit(rc)
"""
    proc = subprocess.run([sys.executable, "-c", worker], capture_output=True, text=True)
    assert proc.returncode == 130
    trace = json.loads(trace_file.read_text(encoding="utf-8"))
    saved = json.loads(log_file.read_text(encoding="utf-8"))
    assert trace["fw1_is_stock"] is True
    assert trace["fw2_is_stock"] is True
    assert saved["status"] == "interrupted"
    assert saved["interruption_type"] == "KeyboardInterrupt"
    assert saved["tool_version"] == __version__
    if mode == "flash_post_fw2":
        assert [op for op in trace["ops"] if VL103_FW1_START <= op[1] < VL103_FW1_END] == []
        assert saved["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
    else:
        assert [op for op in trace["ops"] if VL103_FW2_START <= op[1] < VL103_FW2_END] == []
        assert saved["final_known_state"] == "fw1_stock_verified_fw2_preserved"
