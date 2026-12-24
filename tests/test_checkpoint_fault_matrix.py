"""v0.1.5 fault-injection matrix (96 scenarios = 4 flows x 8 checkpoints x 3 fault types)
plus sequence reconciliation, bounded final-retry, and abrupt-exit robustness tests.
Runs exclusively on FakeSpiFlash in RAM and disposable temporary files.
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
    VL822_REGION_END,
)
from oh102_sw2.crc import patch_vl103_crc
from oh102_sw2.usb_spi import (
    _reconcile_persisted_checkpoint,
    flash_vl103_guarded,
)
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


def _run_matrix_case(
    monkeypatch,
    tmp_path: Path,
    synthetic_spi_512k: bytes,
    synthetic_vl103_rom: bytes,
    target_bytes: bytes,
    *,
    mode: str,
    checkpoint_idx: int,
    fault: str,
) -> dict:
    restore = mode == "restore"
    initial = (
        synthetic_spi_512k[:VL103_FW1_START]
        + target_bytes
        + synthetic_vl103_rom
        + synthetic_spi_512k[VL103_FW2_END:]
        if restore
        else synthetic_spi_512k
    )
    sim = FakeSpiFlash(initial)
    orig_prog = sim.program_64_guarded
    dropped: list[int] = []

    def scripted_program(addr: int, data: bytes):
        if mode.startswith("rollback") and addr == 0x20040 and len(dropped) < (1 if mode == "rollback_ok" else 10):
            dropped.append(1)
            raise RuntimeError("simulated USB drop mid-FW1")
        return orig_prog(addr, data)

    sim.program_64_guarded = scripted_program  # type: ignore[method-assign]

    seen: list[tuple[str | None, str, str]] = []
    committed: list[dict] = []
    injected_at_ops: list[int] = []
    real_replace = os.replace

    def intercepted_replace(src, dst) -> None:
        draft = json.loads(Path(src).read_bytes())
        seen.append((draft["active_stage"], draft["final_known_state"], draft["status"]))

        def _trigger_fault() -> None:
            injected_at_ops.append(len(sim.ops))
            if fault.endswith("kbd"):
                raise KeyboardInterrupt("matrix fault")
            raise OSError("matrix fault")

        if len(seen) == checkpoint_idx and fault.startswith("before"):
            _trigger_fault()
        real_replace(src, dst)
        committed.append(json.loads(Path(dst).read_bytes()))
        if len(seen) == checkpoint_idx and fault.startswith("after"):
            _trigger_fault()

    monkeypatch.setattr(os, "replace", intercepted_replace)
    log_path = tmp_path / f"{mode}_cp{checkpoint_idx}_{fault}.json"

    caught_type: str | None = None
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
        caught_type = type(exc).__name__

    assert list(tmp_path.glob("*.tmp")) == []
    assert log_path.exists()
    final_disk = json.loads(log_path.read_text(encoding="utf-8"))
    assert final_disk == committed[-1]
    assert sim.mem[:VL822_REGION_END] == initial[:VL822_REGION_END]
    assert sim.mem[VL103_FW2_END:] == initial[VL103_FW2_END:]

    return {
        "seen": seen,
        "committed": committed,
        "injected_at_ops": injected_at_ops,
        "remaining_ops": len(sim.ops) - injected_at_ops[0] if injected_at_ops else 0,
        "caught_type": caught_type,
        "final_disk": final_disk,
        "sim": sim,
        "initial": initial,
    }


@pytest.mark.parametrize("mode", ["flash", "restore", "rollback", "rollback_ok"])
def test_reference_flow_checkpoint_count_matches_matrix(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes, mode: str
):
    """Ensure the 8-checkpoint matrix stays synchronized with every reference flow."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    res = _run_matrix_case(
        monkeypatch,
        tmp_path,
        synthetic_spi_512k,
        synthetic_vl103_rom,
        target_bytes,
        mode=mode,
        checkpoint_idx=0,
        fault="",
    )
    assert len(res["seen"]) == 8
    seqs = [c["checkpoint_sequence"] for c in res["committed"]]
    assert seqs == list(range(1, 9))


MATRIX_PARAMS = [
    pytest.param(mode, cp_idx, fault, id=f"{mode}-cp{cp_idx}-{fault}")
    for mode in ("flash", "restore", "rollback", "rollback_ok")
    for cp_idx in range(1, 9)
    for fault in ("before_io", "before_kbd", "after_kbd")
]


@pytest.mark.parametrize(("mode", "cp_idx", "fault"), MATRIX_PARAMS)
def test_checkpoint_fault_matrix_96_scenarios(
    monkeypatch,
    tmp_path: Path,
    synthetic_spi_512k: bytes,
    synthetic_vl103_rom: bytes,
    mode: str,
    cp_idx: int,
    fault: str,
):
    """96 deterministic fault-injection scenarios (192 across both public repos)."""
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    res = _run_matrix_case(
        monkeypatch,
        tmp_path,
        synthetic_spi_512k,
        synthetic_vl103_rom,
        target_bytes,
        mode=mode,
        checkpoint_idx=cp_idx,
        fault=fault,
    )

    assert len(res["injected_at_ops"]) == 1

    committed = res["committed"]
    seqs = [c["checkpoint_sequence"] for c in committed]
    assert len(seqs) == len(set(seqs)), f"Reused checkpoint_sequence: {seqs}"
    assert all(a < b for a, b in zip(seqs, seqs[1:])), f"Non-monotonic sequence: {seqs}"
    op_ids = {c["operation_id"] for c in committed}
    assert len(op_ids) == 1

    if fault.endswith("kbd"):
        assert res["remaining_ops"] == 0

    point_stage, point_state, point_status = res["seen"][cp_idx - 1]
    final_disk = res["final_disk"]
    if cp_idx == 8:
        assert final_disk["status"] != "in_progress"
        assert final_disk["finished_at_utc"]
        assert res["remaining_ops"] == 0
        assert len(res["seen"]) <= 9
        if fault.startswith("before"):
            assert final_disk["logging_errors"]
            if fault == "before_io" or mode.startswith("rollback"):
                assert final_disk["status"] == point_status
                assert final_disk["final_known_state"] == point_state
    if point_status == "succeeded" and fault in ("before_kbd", "after_kbd"):
        assert res["caught_type"] == "KeyboardInterrupt"
        assert final_disk["status"] == "interrupted"
        assert final_disk["failed_stage"] == "finalize"
        assert final_disk["final_audit_status"] == "passed"
        assert final_disk["hardware_operation_completed"] is True
        assert final_disk["telemetry_interrupted"] is True
        assert final_disk["final_known_state"] == point_state
        assert final_disk["finished_at_utc"] is not None

    if fault.endswith("kbd") and point_status != "succeeded":
        assert final_disk["status"] != "succeeded"


# =====================================================================
# GROUP A: Sequence reconciliation edge cases
# =====================================================================


def test_group_a_reconciliation_edge_cases(monkeypatch, tmp_path: Path):
    op_id = "op-reconcile-test"
    log_path = tmp_path / "rec.json"

    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=0,
        prev_ts=None,
        candidate_seq=1,
        candidate_ts="2026-12-22T00:00:01Z",
        prev_reserved_seq=0,
    ) == (0, None, 0, "not_persisted")

    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=2,
        prev_ts="2026-12-22T00:00:00Z",
        candidate_seq=3,
        candidate_ts="2026-12-22T00:00:01Z",
        prev_reserved_seq=2,
    ) == (2, "2026-12-22T00:00:00Z", 3, "ambiguous")

    log_path.write_text("{not valid json", encoding="utf-8")
    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=2,
        prev_ts="2026-12-22T00:00:00Z",
        candidate_seq=3,
        candidate_ts="2026-12-22T00:00:01Z",
        prev_reserved_seq=2,
    ) == (2, "2026-12-22T00:00:00Z", 3, "ambiguous")

    log_path.write_text(json.dumps({"operation_id": "other-op", "checkpoint_sequence": 9}), encoding="utf-8")
    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=0,
        prev_ts=None,
        candidate_seq=1,
        candidate_ts="2026-12-22T00:00:01Z",
        prev_reserved_seq=0,
    ) == (0, None, 0, "not_persisted")
    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=2,
        prev_ts="2026-12-22T00:00:00Z",
        candidate_seq=3,
        candidate_ts="2026-12-22T00:00:01Z",
        prev_reserved_seq=2,
    ) == (2, "2026-12-22T00:00:00Z", 3, "ambiguous")

    log_path.write_text(
        json.dumps(
            {
                "operation_id": op_id,
                "checkpoint_sequence": 5,
                "last_checkpoint_at_utc": "2026-12-22T00:00:05Z",
            }
        ),
        encoding="utf-8",
    )
    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=4,
        prev_ts="2026-12-22T00:00:04Z",
        candidate_seq=5,
        candidate_ts="2026-12-22T00:00:05Z",
        prev_reserved_seq=4,
    ) == (5, "2026-12-22T00:00:05Z", 5, "persisted")

    monkeypatch.setattr(Path, "read_text", lambda *_a, **_k: (_ for _ in ()).throw(KeyboardInterrupt()))
    assert _reconcile_persisted_checkpoint(
        log_path,
        operation_id=op_id,
        prev_seq=4,
        prev_ts="2026-12-22T00:00:04Z",
        candidate_seq=5,
        candidate_ts="2026-12-22T00:00:05Z",
        prev_reserved_seq=4,
    ) == (4, "2026-12-22T00:00:04Z", 5, "ambiguous")


def test_group_a_oserror_after_replace_advances_sequence_without_reuse(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_replace = os.replace
    committed_seqs: list[int] = []
    fired = {"once": False}

    def replace_then_oserror(src, dst) -> None:
        real_replace(src, dst)
        data = json.loads(Path(dst).read_bytes())
        committed_seqs.append(data["checkpoint_sequence"])
        if not fired["once"] and data["final_known_state"] == "fw2_stock_verified_fw1_unchanged":
            fired["once"] = True
            raise OSError("Simulated post-replace dir fsync failure")

    monkeypatch.setattr(os, "replace", replace_then_oserror)
    log_path = tmp_path / "post_replace_io.json"
    rep = flash_vl103_guarded(
        FakeSpiFlash(synthetic_spi_512k),
        synthetic_spi_512k,
        target_bytes,
        acknowledge_brick_risk=True,
        log_path=log_path,
    )
    assert rep["status"] == "succeeded"
    assert fired["once"] is True
    assert len(committed_seqs) == len(set(committed_seqs))
    assert all(a < b for a, b in zip(committed_seqs, committed_seqs[1:]))


# =====================================================================
# GROUP B: Bounded final retry limits & CLI sequence continuity
# =====================================================================


@pytest.mark.parametrize("second_exc", [KeyboardInterrupt("second"), PermissionError("denied"), OSError("full")])
def test_group_b_bounded_final_retry_caps_at_one_and_preserves_previous_json(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes, second_exc: BaseException
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    real_atomic = usb_spi._persist_report_atomic
    final_attempts = {"n": 0}

    def fail_final_and_retry(path: Path, rep: dict) -> None:
        if rep.get("hardware_operation_completed") is True:
            final_attempts["n"] += 1
            if final_attempts["n"] == 1:
                raise KeyboardInterrupt("first Ctrl+C at finalize")
            raise second_exc
        real_atomic(path, rep)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_final_and_retry)
    sim = FakeSpiFlash(synthetic_spi_512k)
    log_path = tmp_path / "retry_cap.json"
    with pytest.raises(KeyboardInterrupt, match="first Ctrl\\+C"):
        flash_vl103_guarded(
            sim, synthetic_spi_512k, target_bytes, acknowledge_brick_risk=True, log_path=log_path
        )
    assert final_attempts["n"] == 2
    assert list(tmp_path.glob("*.tmp")) == []
    disk = json.loads(log_path.read_text(encoding="utf-8"))
    assert disk["final_known_state"] == "fw1_written_pending_final_audit"


def test_group_b_cli_operation_id_and_checkpoint_sequence_strictly_monotonic(
    monkeypatch, tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes
):
    target_bytes = _setup_synth(monkeypatch, synthetic_vl103_rom)
    bak = tmp_path / "bak.bin"
    img = tmp_path / "img.bin"
    log_path = tmp_path / "cli_seq.json"
    bak.write_bytes(synthetic_spi_512k)
    img.write_bytes(target_bytes)

    class DummyDev:
        device_path = "virtual://cli-seq"

    class MockWinUsb:
        def __init__(self, _dp):
            self.sim = FakeSpiFlash(synthetic_spi_512k)

        def __enter__(self):
            return self.sim

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(cli, "discover_billboard_device", lambda: DummyDev())
    monkeypatch.setattr(cli, "GuardedWinUsbSpi", MockWinUsb)

    real_replace = os.replace
    seen_commits: list[tuple[str, int]] = []

    def track_replace(src, dst) -> None:
        real_replace(src, dst)
        d = json.loads(Path(dst).read_bytes())
        seen_commits.append((d["operation_id"], d["checkpoint_sequence"]))

    monkeypatch.setattr(os, "replace", track_replace)
    rc = cli.main(
        [
            "flash",
            "--backup",
            str(bak),
            "--image",
            str(img),
            "--log",
            str(log_path),
            "--i-understand-brick-risk",
        ]
    )
    assert rc == 0
    op_ids = {op for op, _ in seen_commits}
    seqs = [s for _, s in seen_commits]
    assert len(op_ids) == 1
    assert seqs == list(range(1, len(seqs) + 1))


# =====================================================================
# GROUP C: Abrupt subprocess os._exit() around os.replace and final retry
# =====================================================================


@pytest.mark.parametrize("crash_point", ["before_replace", "after_replace", "during_final_retry"])
def test_group_c_abrupt_subprocess_exit_around_atomic_replace_preserves_valid_json(
    tmp_path: Path, crash_point: str
):
    log_path = tmp_path / f"abrupt_{crash_point}.json"
    worker = f"""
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

class VirtualSpi:
    def __init__(self, initial): self.mem = bytearray(initial)
    def read_jedec(self): return EXPECTED_JEDEC_P25Q40H + b"\\x85"
    def read_sr1(self): return 0x00
    def read_sr2(self): return 0x00
    def read_range(self, s, l): return bytes(self.mem[s:s+l])
    def erase_4k_guarded(self, addr):
        usb_spi.assert_erase_address_allowed(addr)
        self.mem[addr:addr+SPI_SECTOR_SIZE] = b"\\xff" * SPI_SECTOR_SIZE
        return 1, 1.0
    def program_64_guarded(self, addr, data):
        usb_spi.assert_program_address_allowed(addr, len(data))
        for i, b in enumerate(data): self.mem[addr+i] &= b
        return 1, 0.5

real_replace = os.replace
mode = {crash_point!r}
final_hits = {{"n": 0}}
def hook_replace(src, dst):
    draft = json.loads(Path(src).read_bytes())
    if mode == "before_replace" and draft.get("final_known_state") == "fw1_write_in_progress_uncertain_fw2_stock_present":
        os._exit(99)
    if mode == "during_final_retry" and draft.get("hardware_operation_completed"):
        final_hits["n"] += 1
        if final_hits["n"] == 1:
            raise KeyboardInterrupt("first")
        os._exit(99)
    real_replace(src, dst)
    if mode == "after_replace" and draft.get("final_known_state") == "fw1_write_in_progress_uncertain_fw2_stock_present":
        os._exit(99)

os.replace = hook_replace
usb_spi.flash_vl103_guarded(
    VirtualSpi(bytes(spi_img)),
    bytes(spi_img),
    target_bytes,
    acknowledge_brick_risk=True,
    log_path=Path({str(log_path)!r}),
)
"""
    proc = subprocess.run([sys.executable, "-c", worker], capture_output=True, text=True)
    assert proc.returncode == 99
    assert log_path.is_file()
    disk = json.loads(log_path.read_text(encoding="utf-8"))
    assert disk["tool_version"] == __version__
    if crash_point == "before_replace":
        assert disk["final_known_state"] == "fw2_stock_verified_fw1_unchanged"
    elif crash_point == "after_replace":
        assert disk["final_known_state"] == "fw1_write_in_progress_uncertain_fw2_stock_present"
    else:
        assert disk["final_known_state"] == "fw1_written_pending_final_audit"


@pytest.mark.parametrize("fault", [
    "backup_size", "target_size", "backup_crc", "target_crc",
    "jedec", "sr1", "sr2", "vl822", "tail",
])
def test_invalid_inputs_or_live_state_never_write(
    monkeypatch, synthetic_spi_512k, synthetic_vl103_rom, fault
):
    backup = synthetic_spi_512k
    target = _setup_synth(monkeypatch, synthetic_vl103_rom)
    sim = FakeSpiFlash(backup)
    if fault == "backup_size":
        backup = backup[:-1]
    elif fault == "target_size":
        target = target[:-1]
    elif fault == "backup_crc":
        backup = bytes(len(backup))
    elif fault == "target_crc":
        target = bytes(len(target))
    elif fault == "jedec":
        sim.jedec = b"bad"
    elif fault in ("sr1", "sr2"):
        setattr(sim, fault, 1)
    else:
        sim.mem[0 if fault == "vl822" else -1] ^= 1
    initial = bytes(sim.mem)
    with pytest.raises(usb_spi.SafetyViolationError):
        flash_vl103_guarded(sim, backup, target, acknowledge_brick_risk=True)
    assert sim.ops == [] and initial == sim.mem


@pytest.mark.parametrize("phase", ["erase", "program", "full_bank"])
def test_bank_readback_faults_stop_at_bank_boundary(synthetic_spi_512k, synthetic_vl103_rom, phase):
    sim = FakeSpiFlash(synthetic_spi_512k)
    read = sim.read_range

    def corrupt(start, length):
        data = read(start, length)
        if (length == VL103_IMAGE_SIZE and phase == "full_bank") or (
            length == SPI_SECTOR_SIZE and phase != "full_bank"
            and (data == bytes([255]) * length) == (phase == "erase")
        ):
            return bytes([data[0] ^ 1]) + data[1:]
        return data

    sim.read_range = corrupt
    with pytest.raises(RuntimeError):
        usb_spi.write_vl103_bank_verified(sim, VL103_FW1_START, synthetic_vl103_rom, "test")
    assert all(VL103_FW1_START <= address < VL103_FW1_END for _, address in sim.ops)
    if phase != "full_bank":
        assert sim.ops.count(("erase", VL103_FW1_START)) == 3


def test_persistent_final_io_error_retains_previous_checkpoint(
    monkeypatch, tmp_path, synthetic_spi_512k, synthetic_vl103_rom
):
    target = _setup_synth(monkeypatch, synthetic_vl103_rom)
    sim = FakeSpiFlash(synthetic_spi_512k)
    persist = usb_spi._persist_report_atomic
    attempts = []

    def fail_final(path, draft):
        if draft["finished_at_utc"]:
            attempts.append(len(sim.ops))
            raise OSError("disk unavailable")
        persist(path, draft)

    monkeypatch.setattr(usb_spi, "_persist_report_atomic", fail_final)
    path = tmp_path / "test.json"
    report = flash_vl103_guarded(sim, synthetic_spi_512k, target,
                                 acknowledge_brick_risk=True, log_path=path)
    assert attempts == [len(sim.ops)] * 2
    assert report["status"] == "succeeded"
    assert len(report["logging_errors"]) == 2
    assert json.loads(path.read_bytes())["status"] == "in_progress"
