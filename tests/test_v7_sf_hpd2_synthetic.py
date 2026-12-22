"""Full offline synthetic-ROM simulation tests for V7-SF-HPD2 (all 11 hooks)."""
from __future__ import annotations

import pytest

from oh102_sw2.crc import verify_vl103_crc
from oh102_sw2.patcher import V7_SF_HPD2_HOOKS, build_v7_sf_hpd2
from oh102_sw2.sim8051 import Sim8051


def _send_vdm(sim: Sim8051, payload: bytes) -> None:
    sim.iram[0x42] = 0x1D
    sim.iram[0x43] = 0x17
    sim.iram[0x2C] = 0x2F
    sim.iram[0x2B] = len(payload) // 4
    sim.iram[0x4B] = 0x10
    sim.xdata[0x28D1] = 0x01
    for i, b in enumerate(payload):
        sim.xdata[0x28D3 + i] = b
    sim.call_func(0x5B3A, max_steps=3000)


def test_refuses_unknown_revision_without_synthetic_flag(synthetic_vl103_rom: bytes):
    with pytest.raises(ValueError, match="does not match Baseus BS-OH102 stock VL103"):
        build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=False)


def test_deterministic_synthetic_build_and_boot_reset_clear(synthetic_vl103_rom: bytes):
    img1, m1 = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)
    img2, m2 = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)
    assert img1 == img2
    assert m1["output_sha256"] == m2["output_sha256"]
    assert m1["hook_count"] == len(V7_SF_HPD2_HOOKS) == 11
    ok, stored, calc = verify_vl103_crc(img1)
    assert ok is True and stored == calc

    sim = Sim8051(img1)
    sim.iram[0x5C] = 0xFF
    sim.xdata[0x2BE0:0x2BE3] = b"\x01\x02\x03"
    sim.call_func(0x5ABA)
    assert sim.iram[0x5C] == 0x00 and bytes(sim.xdata[0x2BE0:0x2BE3]) == b"\x00\x00\x00"

    sim.iram[0x5C] = 0x03
    sim.xdata[0x2BE0:0x2BE3] = b"\x01\x01\x01"
    sim.call_func(0x5867)
    assert sim.iram[0x5C] == 0x00 and bytes(sim.xdata[0x2BE0:0x2BE3]) == b"\x00\x00\x00"


def test_s2_policy_source_first_and_revert(synthetic_vl103_rom: bytes):
    img, _ = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)
    sim = Sim8051(img)

    # Charger negotiated (@0x75=5, 0x2F=1), Port A unattached (0x46=3) -> Source-preferred DRP
    sim.iram[0x46] = 0x03
    sim.iram[0x75] = 0x05
    sim.iram[0x2F] = 0x01
    sim.iram[0x44] = 0x04
    sim.iram[0x45] = 0x03
    sim.call_func(0x18FB)
    assert sim.iram[0x44] == 0x05 and sim.iram[0x45] == 0x06 and sim.read_bit(0x3A) == 1

    # Charger unplugged (@0x75=0) -> reverts to stock Sink-first DRP
    sim.iram[0x75] = 0x00
    sim.iram[0x46] = 0x06
    sim.call_func(0x18FB)
    assert sim.iram[0x44] == 0x04 and sim.iram[0x45] == 0x03 and sim.read_bit(0x3A) == 0


def test_identity_svids_sink_stock_vs_source_pd3(synthetic_vl103_rom: bytes):
    img, _ = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)

    # Source + PD3: official Switch 2 dock 057E:2062 + SVIDs (057E, FF01)
    sim = Sim8051(img)
    sim.iram[0x36] = 0x01
    sim.write_bit(0x03, 1)
    sim.call_func(0x0C99)
    assert bytes(sim.xdata[0x1026:0x1028]) == b"\x7e\x05"
    assert bytes(sim.xdata[0x1030:0x1032]) == b"\x62\x20"

    sim2 = Sim8051(img)
    sim2.iram[0x36] = 0x01
    sim2.write_bit(0x03, 1)
    sim2.call_func(0x0D19)
    assert bytes(sim2.xdata[0x1026:0x102E]) == b"\x7e\x05\x01\xff\x00\x00\x00\x00"

    # Sink (bus-powered, no charger): branches to stock 0x0C9E / 0x0D1E without writing 057E!
    sim3 = Sim8051(img)
    sim3.iram[0x36] = 0x00
    sim3.write_bit(0x03, 1)
    sim3.call_func(0x0C99)
    assert bytes(sim3.xdata[0x1026:0x1028]) == b"\x00\x00"


def test_nintendo_vdm_stages_1_5_6_and_sleep_wake_300ms_gate(synthetic_vl103_rom: bytes):
    img, _ = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)
    sim = Sim8051(img)
    sim.iram[0x36] = 0x01
    sim.write_bit(0x03, 1)
    sim.write_bit(0x38, 1)
    sim.write_bit(0x25, 1)

    # Enter Mode 057E pos 1
    _send_vdm(sim, bytes([0x04, 0xA1, 0x7E, 0x05]))
    assert sim.iram[0x5C] & 0x02
    assert sim.xdata[0x1022] == 0x44

    # Query 01 -> 03 05 01 03
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x01, 0x00, 0x00, 0x00]))
    assert bytes(sim.xdata[0x102A:0x102E]) == bytes([0x03, 0x05, 0x01, 0x03])

    # Query 02 -> 6E 00 03 00 (0x0003006E)
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x02, 0x00, 0x00, 0x00]))
    assert bytes(sim.xdata[0x102A:0x102E]) == bytes([0x6E, 0x00, 0x03, 0x00])

    # Query 04 & 06 -> 16-byte tables
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x04, 0x00, 0x00, 0x00]))
    assert bytes(sim.xdata[0x102A:0x103A]) == bytes.fromhex("da070133616d0106da070133616d0106")
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x06, 0x00, 0x00, 0x00]))
    assert bytes(sim.xdata[0x102A:0x103A]) == bytes.fromhex("da070133686d0106da070133686d0106")

    # DP Status Update hook forces 0x1A (HPD Low) in Source+PD3
    sim.xdata[0x2944] = 0x9A
    sim.write_bit(0x1B, 1)
    sim.call_func(0x0F46)
    assert sim.xdata[0x1026] == 0x1A and sim.read_bit(0x1B) == 0

    # 0x23(0) arrives at t < 300ms (XDATA[0x0070].7 == 0) -> pump MUST hold!
    sim.xdata[0x0070] = 0x00
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x23, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]))
    assert sim.xdata[0x2BE2] == 0x01
    sim.call_func(0x13C3)
    assert sim.xdata[0x2BE2] == 0x01 and sim.read_bit(0x1B) == 0

    # Once t >= 300ms (XDATA[0x0070].7 == 1) -> pump asserts HPD High (0x9A) + bit 0x1B
    sim.xdata[0x0070] = 0x80
    sim.call_func(0x13C3)
    assert sim.xdata[0x2BE2] == 0x00
    assert sim.xdata[0x2944] == 0x9A
    assert sim.read_bit(0x21) == 1 and sim.read_bit(0x1B) == 1

    # 0x23(1) Sleep -> drops HPD Low (0x1A) immediately
    sim.write_bit(0x1B, 0)
    _send_vdm(sim, bytes([0x01, 0x00, 0x7E, 0x05, 0x23, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00]))
    assert sim.xdata[0x2944] == 0x1A and sim.xdata[0x2BE0] == 0x01 and sim.read_bit(0x1B) == 1


def test_15v_5w_power_reserve_hook(synthetic_vl103_rom: bytes):
    img, _ = build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)

    def run_pdo(pdo_type: int, v50: int, i10: int, stock_res: int = 180) -> int:
        sim = Sim8051(img)
        sim.iram[0x67] = 2
        base = 0x2868 + 2 * 7
        sim.xdata[base + 0] = (pdo_type & 0x03) << 6
        sim.xdata[base + 3] = (v50 >> 8) & 0xFF
        sim.xdata[base + 4] = v50 & 0xFF
        sim.xdata[base + 5] = (i10 >> 8) & 0xFF
        sim.xdata[base + 6] = i10 & 0xFF
        sim.iram[0x13] = (stock_res >> 8) & 0xFF
        sim.iram[0x14] = stock_res & 0xFF
        sim.call_func(0x2FCC)
        return (sim.xdata[0x2BF1] << 8) | sim.xdata[0x2BF2]

    assert run_pdo(0, 300, 300) == 50   # 15V/3.0A -> 5.0W reserve (15V/2.67A)
    assert run_pdo(0, 300, 260) == 0    # 15V/2.6A -> 0W floor (>= 2.60A)
    assert run_pdo(0, 300, 200) == 180  # 15V/2.0A -> stock untouched
    assert run_pdo(0, 400, 325) == 180  # 20V/3.25A -> stock untouched
