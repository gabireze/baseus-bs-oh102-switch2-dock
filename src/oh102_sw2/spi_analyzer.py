"""Offline analyzer for Baseus BS-OH102 512 KiB SPI dumps and 32 KiB VL103 images."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Optional

from .constants import (
    SPI_FLASH_SIZE,
    SPI_TAIL_START,
    STOCK_VL103_CRC16_USB,
    STOCK_VL103_SHA256,
    V7_SF_HPD2_CRC16_USB,
    V7_SF_HPD2_SHA256,
    VL103_CAVE_END,
    VL103_CAVE_START,
    VL103_FW1_END,
    VL103_FW1_START,
    VL103_FW2_END,
    VL103_FW2_START,
    VL103_IMAGE_SIZE,
    VL822_REGION_END,
    VL822_REGION_START,
)
from .crc import sha256_hex, verify_vl103_crc


@dataclass(frozen=True)
class BankReport:
    name: str
    offset_start: str
    offset_end: str
    size_bytes: int
    is_erased: bool
    sha256: str
    crc_valid: Optional[bool]
    stored_crc16_usb: Optional[str]
    computed_crc16_usb: Optional[str]
    identified_firmware: str
    cave_7000_7ffd_all_ff: Optional[bool]
    cave_used_bytes: Optional[int]


def _identify_vl103_digest(digest: str, stored_crc: int, crc_ok: bool) -> str:
    if not crc_ok:
        return "corrupted_crc"
    if digest == STOCK_VL103_SHA256 and stored_crc == STOCK_VL103_CRC16_USB:
        return "stock_baseus_138.81.2.38"
    if digest == V7_SF_HPD2_SHA256 and stored_crc == V7_SF_HPD2_CRC16_USB:
        return "patched_v7_sf_hpd2_switch2"
    return "unknown_or_other_revision"


def inspect_vl103_bank(data: bytes, name: str = "FW1", start_addr: int = VL103_FW1_START) -> BankReport:
    """Inspect a single 32 KiB VL103 firmware bank."""
    if len(data) != VL103_IMAGE_SIZE:
        raise ValueError(f"Expected {VL103_IMAGE_SIZE} bytes for VL103 bank {name}, got {len(data)}")

    digest = sha256_hex(data)
    if data == b"\xff" * VL103_IMAGE_SIZE:
        return BankReport(
            name=name,
            offset_start=f"0x{start_addr:05X}",
            offset_end=f"0x{start_addr + VL103_IMAGE_SIZE - 1:05X}",
            size_bytes=VL103_IMAGE_SIZE,
            is_erased=True,
            sha256=digest,
            crc_valid=None,
            stored_crc16_usb=None,
            computed_crc16_usb=None,
            identified_firmware="erased_0xff",
            cave_7000_7ffd_all_ff=True,
            cave_used_bytes=0,
        )

    crc_ok, stored_crc, calc_crc = verify_vl103_crc(data)
    cave = data[VL103_CAVE_START:VL103_CAVE_END]
    cave_all_ff = cave == b"\xff" * len(cave)
    cave_used = sum(1 for b in cave if b != 0xFF)
    ident = _identify_vl103_digest(digest, stored_crc, crc_ok)

    return BankReport(
        name=name,
        offset_start=f"0x{start_addr:05X}",
        offset_end=f"0x{start_addr + VL103_IMAGE_SIZE - 1:05X}",
        size_bytes=VL103_IMAGE_SIZE,
        is_erased=False,
        sha256=digest,
        crc_valid=crc_ok,
        stored_crc16_usb=f"0x{stored_crc:04X}",
        computed_crc16_usb=f"0x{calc_crc:04X}",
        identified_firmware=ident,
        cave_7000_7ffd_all_ff=cave_all_ff,
        cave_used_bytes=cave_used,
    )


def inspect_image(data: bytes) -> Dict:
    """Inspect either a full 512 KiB SPI dump or a standalone 32 KiB VL103 image."""
    if len(data) == VL103_IMAGE_SIZE:
        bank = inspect_vl103_bank(data, name="VL103", start_addr=0x00000)
        return {
            "image_type": "vl103_32k",
            "size_bytes": len(data),
            "sha256": sha256_hex(data),
            "vl103": asdict(bank),
        }

    if len(data) == SPI_FLASH_SIZE:
        vl822 = data[VL822_REGION_START:VL822_REGION_END]
        fw1 = inspect_vl103_bank(data[VL103_FW1_START:VL103_FW1_END], name="FW1", start_addr=VL103_FW1_START)
        fw2 = inspect_vl103_bank(data[VL103_FW2_START:VL103_FW2_END], name="FW2", start_addr=VL103_FW2_START)
        tail = data[SPI_TAIL_START:]
        tail_non_ff = sum(1 for b in tail if b != 0xFF)

        dual_bank_status = "single_bank_fw1_only"
        if not fw1.is_erased and not fw2.is_erased:
            if fw1.sha256 == fw2.sha256:
                dual_bank_status = "mirrored_identical"
            elif fw1.identified_firmware == "patched_v7_sf_hpd2_switch2" and fw2.identified_firmware == "stock_baseus_138.81.2.38":
                dual_bank_status = "fw1_v7_sf_hpd2_fw2_stock_fallback"
            elif fw2.identified_firmware == "stock_baseus_138.81.2.38":
                dual_bank_status = "fw1_custom_fw2_stock_fallback"
            else:
                dual_bank_status = "dual_bank_distinct"

        return {
            "image_type": "spi_flash_512k",
            "size_bytes": len(data),
            "sha256": sha256_hex(data),
            "vl822_region": {
                "offset_start": f"0x{VL822_REGION_START:05X}",
                "offset_end": f"0x{VL822_REGION_END - 1:05X}",
                "size_bytes": len(vl822),
                "sha256": sha256_hex(vl822),
                "non_ff_bytes": sum(1 for b in vl822 if b != 0xFF),
            },
            "vl103_fw1": asdict(fw1),
            "vl103_fw2": asdict(fw2),
            "dual_bank_status": dual_bank_status,
            "tail_region": {
                "offset_start": f"0x{SPI_TAIL_START:05X}",
                "offset_end": f"0x{SPI_FLASH_SIZE - 1:05X}",
                "size_bytes": len(tail),
                "all_ff": tail_non_ff == 0,
                "non_ff_bytes": tail_non_ff,
            },
        }

    raise ValueError(
        f"Unsupported image size: {len(data)} bytes "
        f"(expected {VL103_IMAGE_SIZE} for VL103 32 KiB or {SPI_FLASH_SIZE} for SPI 512 KiB)"
    )


def extract_vl103_slice(data: bytes, bank: str = "fw1") -> bytes:
    """Extract a 32 KiB VL103 slice from either a 32 KiB or 512 KiB dump."""
    if len(data) == VL103_IMAGE_SIZE:
        return data
    if len(data) == SPI_FLASH_SIZE:
        if bank.lower() == "fw1":
            return data[VL103_FW1_START:VL103_FW1_END]
        if bank.lower() == "fw2":
            return data[VL103_FW2_START:VL103_FW2_END]
        raise ValueError(f"Unknown bank {bank!r}; expected 'fw1' or 'fw2'")
    raise ValueError(f"Unsupported image size: {len(data)} bytes")
