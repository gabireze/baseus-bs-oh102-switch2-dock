"""CLI integration tests for `sw2-oh102`."""
from __future__ import annotations

import json
from pathlib import Path

from oh102_sw2.cli import main


def test_cli_inspect_and_verify_rejection(tmp_path: Path, synthetic_spi_512k: bytes, synthetic_vl103_rom: bytes, capsys):
    f512 = tmp_path / "dump.bin"
    f512.write_bytes(synthetic_spi_512k)
    assert main(["inspect", str(f512)]) == 0
    assert json.loads(capsys.readouterr().out)["image_type"] == "spi_flash_512k"

    f32 = tmp_path / "vl103.bin"
    f32.write_bytes(synthetic_vl103_rom)
    assert main(["verify", str(f32)]) == 1
    assert "does not match Baseus BS-OH102 stock VL103" in capsys.readouterr().err
