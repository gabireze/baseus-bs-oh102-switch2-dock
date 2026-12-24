"""Allowlisted public report derived only from local VL103 image bytes."""
from .constants import SPI_FLASH_SIZE, STOCK_VL103_SHA256, VL103_IMAGE_SIZE, V7_SF_HPD2_SHA256
from .spi_analyzer import extract_vl103_slice, inspect_vl103_bank

PATCHES = {V7_SF_HPD2_SHA256: "v7-sf-hpd2"}


def _summarize(image: bytes) -> dict:
    bank = inspect_vl103_bank(image)
    if bank.is_erased:
        identity = "erased"
    elif not bank.crc_valid:
        identity = "invalid_crc"
    elif bank.sha256 == STOCK_VL103_SHA256:
        identity = "stock_138.81.2.38"
    else:
        identity = PATCHES.get(bank.sha256, "unrecognized")
    return {
        "identity": identity,
        "crc_valid": bank.crc_valid,
        "cave_erased": bank.cave_7000_7ffd_all_ff,
    }


def compatibility_report(data: bytes) -> dict:
    """Recognize individual firmware banks without inferring board compatibility."""
    if len(data) == VL103_IMAGE_SIZE:
        banks = {"standalone": _summarize(data)}
    elif len(data) == SPI_FLASH_SIZE:
        banks = {k: _summarize(extract_vl103_slice(data, k)) for k in ("fw1", "fw2")}
    else:
        raise ValueError("Expected 32 KiB or 512 KiB")
    return {
        "schema_version": 1,
        "hardware_compatibility": "not_assessed",
        "banks": banks,
    }
