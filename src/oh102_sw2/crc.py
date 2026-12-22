"""CRC-16/USB and SHA-256 integrity helpers for VIA Labs VL103 images."""
from __future__ import annotations

import hashlib


def crc16_usb(data: bytes) -> int:
    """Compute reflected CRC-16/USB (poly 0x8005 / reflected 0xA001, init 0xFFFF, xorout 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc ^ 0xFFFF


def verify_vl103_crc(image: bytes) -> tuple[bool, int, int]:
    """Return ``(is_valid, stored_crc, computed_crc)`` for a 32 KiB VL103 image."""
    if len(image) < 2:
        raise ValueError(f"VL103 image too short: {len(image)} bytes")
    stored = int.from_bytes(image[-2:], "little")
    computed = crc16_usb(image[:-2])
    return (stored == computed, stored, computed)


def patch_vl103_crc(image: bytearray) -> int:
    """Recompute and write little-endian CRC-16/USB into the last 2 bytes of ``image``."""
    if len(image) < 2:
        raise ValueError(f"VL103 image too short: {len(image)} bytes")
    crc = crc16_usb(bytes(image[:-2]))
    image[-2:] = crc.to_bytes(2, "little")
    return crc


def sha256_hex(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()
