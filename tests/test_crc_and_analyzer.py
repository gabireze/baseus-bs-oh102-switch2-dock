"""Unit tests for CRC-16/USB and SPI 512 KiB / 32 KiB layout analyzer."""
from __future__ import annotations

import pytest

from oh102_sw2.crc import crc16_usb, patch_vl103_crc, verify_vl103_crc
from oh102_sw2.spi_analyzer import extract_vl103_slice, inspect_image

from conftest import make_synthetic_spi_512k, make_synthetic_vl103_rom


def test_crc16_usb_check_vector():
    assert crc16_usb(b"123456789") == 0xB4C8


def test_crc_detects_single_bit_flip(synthetic_vl103_rom: bytes):
    ok, stored, calc = verify_vl103_crc(synthetic_vl103_rom)
    assert ok is True and stored == calc

    corrupted = bytearray(synthetic_vl103_rom)
    corrupted[0x0500] ^= 0x80
    ok2, _, _ = verify_vl103_crc(bytes(corrupted))
    assert ok2 is False

    new_crc = patch_vl103_crc(corrupted)
    ok3, stored3, calc3 = verify_vl103_crc(bytes(corrupted))
    assert ok3 is True and stored3 == calc3 == new_crc


def test_inspect_512k_and_32k(synthetic_vl103_rom: bytes):
    rep32 = inspect_image(synthetic_vl103_rom)
    assert rep32["image_type"] == "vl103_32k"
    assert rep32["vl103"]["crc_valid"] is True

    spi_single = make_synthetic_spi_512k(fw1=synthetic_vl103_rom, fw2=None)
    rep = inspect_image(spi_single)
    assert rep["dual_bank_status"] == "single_bank_fw1_only"
    assert rep["vl103_fw2"]["is_erased"] is True
    assert rep["tail_region"]["all_ff"] is True

    alt = bytearray(make_synthetic_vl103_rom())
    alt[0x7000] = 0x00
    patch_vl103_crc(alt)
    rep_dual = inspect_image(make_synthetic_spi_512k(fw1=bytes(alt), fw2=synthetic_vl103_rom))
    assert rep_dual["dual_bank_status"] == "dual_bank_distinct"


def test_extract_slice_and_bad_size(synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes):
    assert extract_vl103_slice(synthetic_spi_512k, bank="fw1") == synthetic_vl103_rom
    assert extract_vl103_slice(synthetic_spi_512k, bank="fw2") == b"\xff" * 0x8000
    with pytest.raises(ValueError, match="Unsupported image size"):
        inspect_image(b"\x00" * 512)
