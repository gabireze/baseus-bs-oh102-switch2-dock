"""Command-line interface for Baseus BS-OH102 Switch 2 dock patcher (`sw2-oh102`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .diagnostics import compatibility_report
from .constants import SPI_FLASH_SIZE, VL103_FW1_END, VL103_FW1_START
from .patcher import build_v7_sf_hpd2, validate_stock_image
from .spi_analyzer import extract_vl103_slice, inspect_image
from .usb_spi import (
    GuardedWinUsbSpi,
    SafetyViolationError,
    _format_exception,
    _persist_report_atomic,
    _persist_report_safely,
    _utc_now_iso,
    assert_log_path_safe,
    discover_billboard_device,
    flash_vl103_guarded,
    new_flash_report,
    read_and_verify_double_dump,
)


def _cmd_report(args: argparse.Namespace) -> int:
    image = Path(args.image)
    if not image.is_file():
        raise ValueError("Expected a regular offline image file")
    with image.open("rb") as stream:
        report = compatibility_report(stream.read(SPI_FLASH_SIZE + 1))
    payload = json.dumps(report, indent=2) + "\n"
    if args.output is None:
        print(payload, end="")
    else:
        out = Path(args.output)
        if out.suffix.lower() != ".json":
            raise ValueError("Use a new .json file for the sanitized report")
        with out.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    data = Path(args.image).read_bytes()
    print(json.dumps(inspect_image(data), indent=2))
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    raw = Path(args.image).read_bytes()
    vl103 = extract_vl103_slice(raw, bank=args.bank)
    report = validate_stock_image(vl103, allow_synthetic=False)
    print(json.dumps({"target": "v7-sf-hpd2", "verification": report}, indent=2))
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    raw = Path(args.input).read_bytes()
    stock = extract_vl103_slice(raw, bank=args.bank)
    patched, manifest = build_v7_sf_hpd2(stock)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(patched)
        manifest["output_path"] = str(out_path)
    if args.manifest:
        m_path = Path(args.manifest)
        m_path.parent.mkdir(parents=True, exist_ok=True)
        m_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


def _cmd_dump(args: argparse.Namespace) -> int:
    dev = discover_billboard_device()
    with GuardedWinUsbSpi(dev.device_path) as spi:
        data, report = read_and_verify_double_dump(spi)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    report["output_path"] = str(out_path)
    report["analysis"] = inspect_image(data)
    print(json.dumps(report, indent=2))
    return 0


def _cmd_flash(args: argparse.Namespace) -> int:
    backup_path = Path(args.backup)
    image_path = Path(args.image)
    log_path = Path(args.log) if args.log else None
    protected = (backup_path, image_path)

    assert_log_path_safe(log_path, protected)
    init_report = new_flash_report(is_stock_restore=False)
    init_report["active_stage"] = "cli_init_read_files"
    if log_path is not None:
        now = _utc_now_iso()
        init_report["checkpoint_sequence"] = 1
        init_report["last_checkpoint_at_utc"] = now
        init_report["updated_at_utc"] = now
        try:
            _persist_report_atomic(log_path, init_report)
        except Exception as exc:
            raise SafetyViolationError(
                f"Aborting before flash: requested --log destination '{log_path}' is unavailable: {exc}"
            ) from exc

    init_stage = "cli_init_read_files"
    try:
        backup = backup_path.read_bytes()
        target = image_path.read_bytes()
        init_stage = "cli_init_winusb_open"
        init_report["active_stage"] = init_stage
        dev = discover_billboard_device()
        spi_ctx = GuardedWinUsbSpi(dev.device_path)
        spi = spi_ctx.__enter__()
    except KeyboardInterrupt as kbd_exc:
        init_report["status"] = "interrupted"
        init_report["interruption_type"] = "KeyboardInterrupt"
        init_report["failed_stage"] = init_stage
        init_report["original_error"] = _format_exception(kbd_exc)
        finished = _utc_now_iso()
        init_report["finished_at_utc"] = finished
        init_report["updated_at_utc"] = finished
        _persist_report_safely(log_path, init_report, stage=init_stage, suppress_interrupt=True)
        raise
    except Exception as exc:
        init_report["status"] = "failed_before_flash"
        init_report["failed_stage"] = init_stage
        init_report["original_error"] = _format_exception(exc)
        finished = _utc_now_iso()
        init_report["finished_at_utc"] = finished
        init_report["updated_at_utc"] = finished
        _persist_report_safely(log_path, init_report, stage=init_stage, suppress_interrupt=True)
        raise

    try:
        report = flash_vl103_guarded(
            spi,
            backup,
            target,
            acknowledge_brick_risk=args.i_understand_brick_risk,
            is_stock_restore=False,
            log_path=log_path,
            protected_paths=protected,
            operation_id=init_report["operation_id"],
            initial_checkpoint_sequence=init_report["checkpoint_sequence"],
            initial_checkpoint_at_utc=init_report["last_checkpoint_at_utc"],
        )
    finally:
        spi_ctx.__exit__(None, None, None)

    print(json.dumps(report, indent=2))
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    backup_path = Path(args.backup)
    log_path = Path(args.log) if args.log else None
    protected = (backup_path,)

    assert_log_path_safe(log_path, protected)
    init_report = new_flash_report(is_stock_restore=True)
    init_report["active_stage"] = "cli_init_read_files"
    if log_path is not None:
        now = _utc_now_iso()
        init_report["checkpoint_sequence"] = 1
        init_report["last_checkpoint_at_utc"] = now
        init_report["updated_at_utc"] = now
        try:
            _persist_report_atomic(log_path, init_report)
        except Exception as exc:
            raise SafetyViolationError(
                f"Aborting before restore: requested --log destination '{log_path}' is unavailable: {exc}"
            ) from exc

    init_stage = "cli_init_read_files"
    try:
        backup = backup_path.read_bytes()
        stock_32k = backup[VL103_FW1_START:VL103_FW1_END]
        init_stage = "cli_init_winusb_open"
        init_report["active_stage"] = init_stage
        dev = discover_billboard_device()
        spi_ctx = GuardedWinUsbSpi(dev.device_path)
        spi = spi_ctx.__enter__()
    except KeyboardInterrupt as kbd_exc:
        init_report["status"] = "interrupted"
        init_report["interruption_type"] = "KeyboardInterrupt"
        init_report["failed_stage"] = init_stage
        init_report["original_error"] = _format_exception(kbd_exc)
        finished = _utc_now_iso()
        init_report["finished_at_utc"] = finished
        init_report["updated_at_utc"] = finished
        _persist_report_safely(log_path, init_report, stage=init_stage, suppress_interrupt=True)
        raise
    except Exception as exc:
        init_report["status"] = "failed_before_flash"
        init_report["failed_stage"] = init_stage
        init_report["original_error"] = _format_exception(exc)
        finished = _utc_now_iso()
        init_report["finished_at_utc"] = finished
        init_report["updated_at_utc"] = finished
        _persist_report_safely(log_path, init_report, stage=init_stage, suppress_interrupt=True)
        raise

    try:
        report = flash_vl103_guarded(
            spi,
            backup,
            stock_32k,
            acknowledge_brick_risk=args.i_understand_brick_risk,
            is_stock_restore=True,
            clear_fw2_on_stock=args.clear_fw2,
            log_path=log_path,
            protected_paths=protected,
            operation_id=init_report["operation_id"],
            initial_checkpoint_sequence=init_report["checkpoint_sequence"],
            initial_checkpoint_at_utc=init_report["last_checkpoint_at_utc"],
        )
    finally:
        spi_ctx.__exit__(None, None, None)

    print(json.dumps(report, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sw2-oh102",
        description=(
            "Baseus BS-OH102 (StarJoy 8-in-1) Nintendo Switch 2 (23.6.0) 4K@60Hz HDR10 "
            "dock patcher & guarded dual-bank WinUSB SPI toolkit."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_report = sub.add_parser("report", help="Summarize firmware matches offline without hashes or paths")
    p_report.add_argument("image", help="Existing 32 KiB bank or 512 KiB SPI image")
    p_report.add_argument("--output", help="Create a new JSON file instead of printing to stdout")
    p_report.set_defaults(func=_cmd_report)

    p_ins = sub.add_parser("inspect", help="Inspect a 512 KiB SPI dump or 32 KiB VL103 image (offline)")
    p_ins.add_argument("image", help="Path to 512 KiB SPI dump or 32 KiB VL103 .bin image")
    p_ins.set_defaults(func=_cmd_inspect)

    p_ver = sub.add_parser("verify", help="Verify stock VL103 138.81.2.38 SHA-256, CRC, and all 11 hook sites (offline)")
    p_ver.add_argument("image", help="Path to 512 KiB SPI dump or 32 KiB VL103 stock image")
    p_ver.add_argument("--bank", choices=("fw1", "fw2"), default="fw1", help="Bank to inspect if input is 512 KiB")
    p_ver.set_defaults(func=_cmd_verify)

    p_bld = sub.add_parser("build", help="Deterministically build V7-SF-HPD2 (CRC 0x2076) from your stock dump (offline)")
    p_bld.add_argument("--input", required=True, help="Path to your own 512 KiB SPI dump or 32 KiB VL103 stock image")
    p_bld.add_argument("--output", help="Path to write the generated 32 KiB V7-SF-HPD2 image")
    p_bld.add_argument("--manifest", help="Optional path to write JSON build manifest")
    p_bld.add_argument("--bank", choices=("fw1", "fw2"), default="fw1", help="Bank to read if input is 512 KiB")
    p_bld.set_defaults(func=_cmd_build)

    p_dmp = sub.add_parser("dump", help="Read-only double-verified 512 KiB SPI backup via WinUSB (Windows)")
    p_dmp.add_argument("--output", required=True, help="Output path for the 512 KiB factory SPI backup")
    p_dmp.set_defaults(func=_cmd_dump)

    p_fls = sub.add_parser("flash", help="Guarded dual-bank V7-SF-HPD2 flasher via WinUSB (Windows, USE AT YOUR OWN RISK)")
    p_fls.add_argument("--backup", required=True, help="Verified 512 KiB factory SPI backup")
    p_fls.add_argument("--image", required=True, help="32 KiB V7-SF-HPD2 image to write to FW1 (0x20000..0x27FFF)")
    p_fls.add_argument("--log", help="Optional path to save JSON flash audit report")
    p_fls.add_argument(
        "--i-understand-brick-risk",
        action="store_true",
        help="Required acknowledgment that flashing SPI NOR can brick hardware if interrupted or mismatched",
    )
    p_fls.set_defaults(func=_cmd_flash)

    p_rst = sub.add_parser("restore", help="Restore factory stock VL103 firmware to FW1 from 512 KiB backup (Windows)")
    p_rst.add_argument("--backup", required=True, help="Verified 512 KiB factory SPI backup")
    p_rst.add_argument("--clear-fw2", action="store_true", help="Also erase FW2 (0x28000..0x2FFFF) back to 0xFF")
    p_rst.add_argument("--log", help="Optional path to save JSON restore audit report")
    p_rst.add_argument(
        "--i-understand-brick-risk",
        action="store_true",
        help="Required acknowledgment before writing SPI flash",
    )
    p_rst.set_defaults(func=_cmd_restore)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("ERROR: Operation interrupted by user (KeyboardInterrupt).", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
