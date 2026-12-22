"""SHA-256-locked, deterministic offline builder for Baseus BS-OH102 V7-SF-HPD2 (Switch 2 23.6.0).

Strictly offline: never opens USB devices and never modifies stock backups.
Produces the exact 32 KiB VL103 image (CRC-16/USB 0x2076, SHA-256 e63a4109...)
physically validated on Baseus BS-OH102 (VL822 06D4 + VL103 138.81.2.38 +
Realtek "Dp1.4" FW 2.0) with Nintendo Switch 2 (system 23.6.0) in 4K@60Hz HDR10.
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Dict, Tuple

from .asm8051 import assemble
from .constants import (
    STOCK_VL103_CRC16_USB,
    STOCK_VL103_SHA256,
    STOCK_VL103_VERSION,
    V7_SF_HPD2_CRC16_USB,
    V7_SF_HPD2_SHA256,
    VL103_CAVE_END,
    VL103_CAVE_START,
    VL103_IMAGE_SIZE,
)
from .crc import crc16_usb, patch_vl103_crc, sha256_hex, verify_vl103_crc


@dataclass(frozen=True)
class HookSpec:
    offset: int
    expected_old: bytes
    replacement: bytes
    description: str


V7_SF_HPD2_HOOKS: Tuple[HookSpec, ...] = (
    HookSpec(
        0x5ABA,
        bytes.fromhex("02 15 99"),
        bytes.fromhex("02 7a 10"),
        "Post-init boot veneer (clear IRAM 0x5C + XDATA 0x2BE0..0x2BE2)",
    ),
    HookSpec(
        0x5867,
        bytes.fromhex("e4 90 2a 28"),
        bytes.fromhex("02 7a 00 00"),
        "Common PD reset veneer (clear IRAM 0x5C + XDATA 0x2BE0..0x2BE2)",
    ),
    HookSpec(
        0x1376,
        bytes.fromhex("02 47 37"),
        bytes.fromhex("02 7a 20"),
        "Control message hook (passes straight to stock 0x4737 when probe inactive)",
    ),
    HookSpec(
        0x13C3,
        bytes.fromhex("90 2a 39 e0"),
        bytes.fromhex("02 77 00 00"),
        "Src_Ready 300 ms HPD-gate wake pump + exact stock DR_SWAP timer",
    ),
    HookSpec(
        0x5B3A,
        bytes.fromhex("e5 2c 24 de"),
        bytes.fromhex("02 70 00 00"),
        "Source data router (Nintendo 057E VDM Stages 1/5/6 + Sleep/Wake HPD)",
    ),
    HookSpec(
        0x2FCC,
        bytes.fromhex("12 28 87"),
        bytes.fromhex("12 7b 40"),
        "15.0 V >= 2.60 A Fixed-PDO 5.0 W hub power reserve (quotient call)",
    ),
    HookSpec(
        0x2FD3,
        bytes.fromhex("12 28 87"),
        bytes.fromhex("12 7b 40"),
        "15.0 V >= 2.60 A Fixed-PDO 5.0 W hub power reserve (remainder call)",
    ),
    HookSpec(
        0x0C99,
        bytes.fromhex("7f 05 12 55 3b"),
        bytes.fromhex("02 7c 40 00 00"),
        "Source+PD3 Discover Identity (057E:2062); Sink/PD2 100% stock",
    ),
    HookSpec(
        0x0D19,
        bytes.fromhex("7f 02 12 55 3b"),
        bytes.fromhex("02 7c a0 00 00"),
        "Source+PD3 Discover SVIDs (057E + FF01); Sink/PD2 100% stock",
    ),
    HookSpec(
        0x18FB,
        bytes.fromhex("20 3a 1c"),
        bytes.fromhex("02 7d 60"),
        "Source-first Port A DRP policy when external PD charger negotiated (s2_policy)",
    ),
    HookSpec(
        0x0F46,
        bytes.fromhex("12 34 2b"),
        bytes.fromhex("12 7d c0"),
        "Source+PD3 DP Status Update HPD Low (0x1A); Sink/PD2 100% stock",
    ),
)

EXPECTED_ENTRY_LABELS: Dict[str, int] = {
    "source_router": 0x7000,
    "sw2_sleep_hook": 0x7550,
    "sw2_wake_hpd_pump": 0x7630,
    "clear_priv_state": 0x7680,
    "pre_dr_swap_hook": 0x7700,
    "reset_veneer": 0x7A00,
    "boot_veneer": 0x7A10,
    "ctrl_probe_hook": 0x7A20,
    "power_15v_hook": 0x7B40,
    "identity_hook": 0x7C40,
    "svid_hook": 0x7CA0,
    "s2_policy": 0x7D60,
    "dp_status_hook": 0x7DC0,
}


def load_v7_asm_source(asm_path: Path | None = None) -> str:
    """Load `baseus_v7_sf_hpd2.asm` from an explicit path or bundled package data."""
    if asm_path is not None:
        return asm_path.read_text(encoding="utf-8")
    return resources.files(__package__).joinpath("asm", "baseus_v7_sf_hpd2.asm").read_text(encoding="utf-8")


def default_asm_path() -> Path:
    """Locate the repository's `firmware/vl103_138_81_2_38/baseus_v7_sf_hpd2.asm` in a git checkout."""
    candidate = (
        Path(__file__).resolve().parents[2]
        / "firmware"
        / "vl103_138_81_2_38"
        / "baseus_v7_sf_hpd2.asm"
    )
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"Could not locate V7-SF-HPD2 assembly file at {candidate}")


def validate_stock_image(stock: bytes, *, allow_synthetic: bool = False) -> Dict:
    """Validate geometry, SHA-256, CRC-16/USB, erased cave, and all 11 hook guard bytes."""
    if len(stock) != VL103_IMAGE_SIZE:
        raise ValueError(f"Expected {VL103_IMAGE_SIZE} bytes, got {len(stock)}")

    digest = sha256_hex(stock)
    crc_ok, stored_crc, calc_crc = verify_vl103_crc(stock)
    if not crc_ok:
        raise ValueError(f"CRC-16/USB mismatch: stored=0x{stored_crc:04X}, computed=0x{calc_crc:04X}")

    if not allow_synthetic:
        if digest != STOCK_VL103_SHA256:
            raise ValueError(
                f"Input SHA-256 ({digest}) does not match Baseus BS-OH102 stock VL103 "
                f"{STOCK_VL103_VERSION} ({STOCK_VL103_SHA256}). Refusing to patch an "
                "unverified hardware or firmware revision."
            )
        if stored_crc != STOCK_VL103_CRC16_USB:
            raise ValueError(
                f"Input CRC-16/USB (0x{stored_crc:04X}) does not match stock 0x{STOCK_VL103_CRC16_USB:04X}"
            )

    if stock[VL103_CAVE_START:VL103_CAVE_END] != b"\xff" * (VL103_CAVE_END - VL103_CAVE_START):
        raise ValueError("CODE cave 0x7000..0x7FFD is not erased (0xFF)")

    for h in V7_SF_HPD2_HOOKS:
        if len(h.expected_old) != len(h.replacement):
            raise ValueError(f"Hook length mismatch at 0x{h.offset:04X}: {h.description}")
        actual = stock[h.offset : h.offset + len(h.expected_old)]
        if actual != h.expected_old:
            raise ValueError(
                f"Hook guard failed at 0x{h.offset:04X} ({h.description}): "
                f"expected {h.expected_old.hex(' ')}, got {actual.hex(' ')}"
            )

    return {
        "valid": True,
        "synthetic_mode": allow_synthetic,
        "stock_version": STOCK_VL103_VERSION,
        "sha256": digest,
        "crc16_usb": f"0x{stored_crc:04X}",
        "checked_hooks": len(V7_SF_HPD2_HOOKS),
        "cave_erased_bytes": VL103_CAVE_END - VL103_CAVE_START,
    }


def build_v7_sf_hpd2(
    stock: bytes,
    *,
    asm_path: Path | None = None,
    allow_synthetic: bool = False,
) -> Tuple[bytes, Dict]:
    """Deterministically build the hardware-validated V7-SF-HPD2 32 KiB VL103 image."""
    validate_stock_image(stock, allow_synthetic=allow_synthetic)

    asm_text = load_v7_asm_source(asm_path)
    overlay, labels = assemble(
        asm_text,
        allowed_ranges=((VL103_CAVE_START, VL103_CAVE_END),),
    )

    for name, addr in EXPECTED_ENTRY_LABELS.items():
        if labels.get(name) != addr:
            raise ValueError(
                f"Entry label {name!r} resolved to 0x{labels.get(name, 0):04X}, expected 0x{addr:04X}"
            )

    patched = bytearray(stock)
    allowed = set(overlay.keys()) | {0x7FFE, 0x7FFF}
    for h in V7_SF_HPD2_HOOKS:
        patched[h.offset : h.offset + len(h.replacement)] = h.replacement
        allowed.update(range(h.offset, h.offset + len(h.replacement)))
    for addr, byte_val in overlay.items():
        patched[addr] = byte_val

    new_crc = patch_vl103_crc(patched)
    patched_bytes = bytes(patched)

    changed = [i for i, (a, b) in enumerate(zip(stock, patched_bytes)) if a != b]
    if not set(changed) <= allowed:
        raise ValueError("Internal safety error: unexpected byte mutation outside hooks/cave/CRC")

    crc_ok, stored_crc, calc_crc = verify_vl103_crc(patched_bytes)
    if not crc_ok or stored_crc != new_crc or calc_crc != new_crc:
        raise ValueError("Final CRC-16/USB verification failed")

    out_sha = sha256_hex(patched_bytes)
    if not allow_synthetic:
        if out_sha != V7_SF_HPD2_SHA256 or new_crc != V7_SF_HPD2_CRC16_USB:
            raise ValueError(
                f"Deterministic build mismatch: got sha256={out_sha}, crc=0x{new_crc:04X}; "
                f"expected sha256={V7_SF_HPD2_SHA256}, crc=0x{V7_SF_HPD2_CRC16_USB:04X}"
            )

    manifest = {
        "variant": "baseus-bs-oh102-vl103-v7-sf-hpd2",
        "hardware_validated_switch2_os": "23.6.0",
        "synthetic_mode": allow_synthetic,
        "reproducibility_verified": not allow_synthetic,
        "stock_version": STOCK_VL103_VERSION,
        "input_sha256": sha256_hex(stock),
        "input_crc16_usb": f"0x{crc16_usb(stock[:-2]):04X}",
        "output_sha256": out_sha,
        "output_crc16_usb": f"0x{new_crc:04X}",
        "overlay_bytes": len(overlay),
        "overlay_range": [f"0x{min(overlay):04X}", f"0x{max(overlay):04X}"],
        "hook_count": len(V7_SF_HPD2_HOOKS),
        "total_changed_bytes": len(changed),
        "private_state_iram": "0x5C",
        "private_state_xdata": ["0x2BE0", "0x2BE1", "0x2BE2"],
        "hooks": [
            {
                "offset": f"0x{h.offset:04X}",
                "old": h.expected_old.hex(" "),
                "new": h.replacement.hex(" "),
                "purpose": h.description,
            }
            for h in V7_SF_HPD2_HOOKS
        ],
    }
    return patched_bytes, manifest
