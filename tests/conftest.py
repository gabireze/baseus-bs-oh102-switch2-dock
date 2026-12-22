"""Pytest fixtures providing 100% synthetic in-memory 8051 / SPI test images.

No proprietary vendor firmware binaries exist anywhere in this repository.
"""
from __future__ import annotations

import pytest

from oh102_sw2.constants import (
    SPI_FLASH_SIZE,
    VL103_FW1_END,
    VL103_FW1_START,
    VL103_IMAGE_SIZE,
)
from oh102_sw2.crc import patch_vl103_crc
from oh102_sw2.patcher import V7_SF_HPD2_HOOKS


def make_synthetic_vl103_rom() -> bytes:
    """Create a deterministic, 100% synthetic 32 KiB 8051 ROM with realistic stubs at all 11 V7-SF-HPD2 hook sites."""
    rom = bytearray(b"\xff" * VL103_IMAGE_SIZE)
    rom[0x0000:0x7000] = b"\x00" * 0x7000

    for hook in V7_SF_HPD2_HOOKS:
        rom[hook.offset : hook.offset + len(hook.expected_old)] = hook.expected_old

    # Stock return / callee stubs used by V7-SF-HPD2 assembly:
    rom[0x1599] = 0x22  # boot_veneer target
    rom[0x586B] = 0x22  # reset_veneer continuation
    rom[0x191A] = 0x22  # s2_policy continuation
    rom[0x4737] = 0x22  # ctrl_probe_hook stock fallback
    rom[0x13CA] = 0x22  # pre_dr_swap_hook DR_SWAP timer branch
    rom[0x13D8] = 0x22  # pre_dr_swap_hook skip branch
    rom[0x5B3E] = 0x22  # source_router fallback continuation
    rom[0x553B] = 0x22  # VDM header builder stub
    rom[0x0C9E] = 0x22  # stock Discover Identity continuation
    rom[0x0CED] = 0x22  # stock Discover Identity TX epilogue
    rom[0x0D1E] = 0x22  # stock Discover SVIDs continuation
    rom[0x0D73] = 0x22  # stock Discover SVIDs TX epilogue
    rom[0x0F49] = 0x22  # after LCALL 0x342B at 0x0F46
    rom[0x2FCF] = 0x22  # after LCALL 0x2887 at 0x2FCC
    rom[0x2FD6] = 0x22  # after LCALL 0x2887 at 0x2FD3

    # 0x632C: stock TX trigger stub -> writes 0x01 to XDATA[0x103E] (triggers Sim8051 TX capture) and RET
    rom[0x632C : 0x632C + 7] = bytes([0x90, 0x10, 0x3E, 0x74, 0x01, 0xF0, 0x22])

    # 0x342B: stock DP Status Update builder -> records XDATA[0x2944] into XDATA[0x1026] and RET
    rom[0x342B : 0x342B + 9] = bytes([
        0x90, 0x29, 0x44,  # MOV DPTR, #0x2944
        0xE0,              # MOVX A, @DPTR
        0x90, 0x10, 0x26,  # MOV DPTR, #0x1026
        0xF0,              # MOVX @DPTR, A
        0x22,              # RET
    ])

    # 0x2887: stock 16-bit reserve divider stub -> copies IRAM 0x13->XDATA[0x2BF1], 0x14->XDATA[0x2BF2], RET
    rom[0x2887 : 0x2887 + 11] = bytes([
        0x90, 0x2B, 0xF1,
        0xE5, 0x13,
        0xF0,
        0xA3,
        0xE5, 0x14,
        0xF0,
        0x22,
    ])

    patch_vl103_crc(rom)
    return bytes(rom)


def make_synthetic_spi_512k(fw1: bytes | None = None, fw2: bytes | None = None) -> bytes:
    spi = bytearray(b"\xff" * SPI_FLASH_SIZE)
    spi[0x00000:0x00010] = b"SYNTH_VL822_HDR!"
    spi[0x02000:0x02010] = b"SYNTH_VL822_CODE"
    vl103_fw1 = fw1 if fw1 is not None else make_synthetic_vl103_rom()
    spi[VL103_FW1_START:VL103_FW1_END] = vl103_fw1
    if fw2 is not None:
        spi[0x28000:0x30000] = fw2
    return bytes(spi)


@pytest.fixture
def synthetic_vl103_rom() -> bytes:
    return make_synthetic_vl103_rom()


@pytest.fixture
def synthetic_spi_512k(synthetic_vl103_rom: bytes) -> bytes:
    return make_synthetic_spi_512k(fw1=synthetic_vl103_rom)
