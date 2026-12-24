"""Offline reporting and CLI tests with synthetic images and no device access."""
import hashlib
import json
from unittest.mock import MagicMock, Mock

import pytest

from oh102_sw2 import cli, diagnostics, spi_analyzer


@pytest.fixture(autouse=True)
def block_device(monkeypatch):
    monkeypatch.setattr(cli, "discover_billboard_device", Mock(side_effect=AssertionError))
    monkeypatch.setattr(cli, "GuardedWinUsbSpi", Mock(side_effect=AssertionError))


def test_public_report_has_only_expected_fields(tmp_path, capsys, synthetic_spi_512k):
    private = tmp_path / "private-device-name.bin"
    private.write_bytes(synthetic_spi_512k)
    assert cli.main(["report", str(private)]) == 0
    text = capsys.readouterr().out
    report = json.loads(text)
    assert report == {
        "schema_version": 1, "hardware_compatibility": "not_assessed",
        "banks": {
            "fw1": {"identity": "unrecognized", "crc_valid": True, "cave_erased": True},
            "fw2": {"identity": "erased", "crc_valid": None, "cave_erased": True},
        },
    }
    out = tmp_path / "public.json"
    args = ["report", str(private), "--output", str(out)]
    assert cli.main(args) == 0
    assert out.read_text() == text
    assert not capsys.readouterr().out
    out.write_bytes(b"existing")
    assert cli.main(args) == 1
    assert out.read_bytes() == b"existing"
    assert cli.main(args[:-1] + [str(private)]) == 1
    assert private.read_bytes() == synthetic_spi_512k


def test_standalone_discriminates_identity_from_crc(monkeypatch, synthetic_vl103_rom):
    digest = hashlib.sha256(synthetic_vl103_rom).hexdigest()
    monkeypatch.setitem(diagnostics.PATCHES, digest, "fixture")

    def identity(data):
        return diagnostics.compatibility_report(data)["banks"]["standalone"]["identity"]

    assert identity(synthetic_vl103_rom) == "fixture"
    monkeypatch.setattr(diagnostics, "STOCK_VL103_SHA256", digest)
    assert identity(synthetic_vl103_rom) == "stock_138.81.2.38"
    damaged = bytes([synthetic_vl103_rom[0] ^ 1]) + synthetic_vl103_rom[1:]
    assert identity(damaged) == "invalid_crc"


@pytest.mark.parametrize("size", [0, 32767, 32769, 524289])
def test_no_partial_export(size, tmp_path, capsys):
    out = tmp_path / "result.json"
    image = tmp_path / "bad.bin"
    args = ["report", str(image), "--output", str(out)]
    assert cli.main(args) == 1
    image.write_bytes(bytes(size))
    assert cli.main(args) == 1
    assert not out.exists()
    assert not capsys.readouterr().out


def test_slice_errors(synthetic_spi_512k):
    with pytest.raises(ValueError):
        spi_analyzer.extract_vl103_slice(synthetic_spi_512k, "unavailable")
    with pytest.raises(ValueError):
        spi_analyzer.extract_vl103_slice(b"")
    with pytest.raises(ValueError):
        spi_analyzer.inspect_vl103_bank(b"")


@pytest.fixture
def transport(monkeypatch):
    context = MagicMock()
    monkeypatch.setattr(cli, "discover_billboard_device", Mock())
    monkeypatch.setattr(cli, "GuardedWinUsbSpi", Mock(return_value=context))
    return context


def test_dump_to_local_analysis(transport, tmp_path, synthetic_spi_512k, capsys):
    fake = transport.__enter__.return_value
    fake.read_jedec.return_value = bytes.fromhex("85601300")
    fake.read_sr1.return_value = fake.read_sr2.return_value = 0
    fake.read_range.return_value = synthetic_spi_512k
    dest = tmp_path / "backup" / "test.bin"
    assert cli.main(["dump", "--output", str(dest)]) == 0
    assert dest.read_bytes() == synthetic_spi_512k
    assert json.loads(capsys.readouterr().out)["double_read_verified"]
    transport.__exit__.assert_called_once()
    assert fake.read_range.call_count == 2


@pytest.mark.parametrize("cmd", ["restore", "flash"])
@pytest.mark.parametrize("fault", ["open", "initial_log", "interrupt", "none"])
def test_cli_lifecycle(cmd, fault, transport, tmp_path, monkeypatch, synthetic_spi_512k):
    backup = tmp_path / "test.bin"
    backup.write_bytes(synthetic_spi_512k)
    log = tmp_path / "run.json"
    args = [cmd, "--backup", str(backup), "--log", str(log), "--i-understand-brick-risk"]
    if cmd == "flash":
        target = tmp_path / "target.bin"
        target.write_bytes(bytes(32768))
        args += ["--image", str(target)]
    guard = Mock(return_value={"status": "synthetic"})
    monkeypatch.setattr(cli, "flash_vl103_guarded", guard)
    if fault == "initial_log":
        monkeypatch.setattr(cli, "_persist_report_atomic", Mock(side_effect=OSError))
        assert cli.main(args) == 1
        transport.__enter__.assert_not_called()
    elif fault == "none":
        assert cli.main(args) == 0
        assert guard.call_args.kwargs["is_stock_restore"] == (cmd == "restore")
        transport.__exit__.assert_called_once()
        return
    else:
        transport.__enter__.side_effect = KeyboardInterrupt if fault == "interrupt" else OSError
        assert cli.main(args) == (130 if fault == "interrupt" else 1)
        report = json.loads(log.read_bytes())
        assert report["failed_stage"] == "cli_init_winusb_open"
        assert report["status"] == ("interrupted" if fault == "interrupt" else "failed_before_flash")
    guard.assert_not_called()


def test_build_output_and_manifest(monkeypatch, synthetic_vl103_rom, tmp_path, capsys):
    source = tmp_path / "source.bin"
    source.write_bytes(synthetic_vl103_rom)
    dest = tmp_path / "out" / "result.bin"
    manifest = tmp_path / "out" / "manifest.json"
    build = Mock(return_value=(b"synthetic", {"example": True}))
    monkeypatch.setattr(cli, "build_v7_sf_hpd2", build)
    assert cli.main(["build", "--input", str(source), "--output", str(dest),
                     "--manifest", str(manifest)]) == 0
    assert dest.read_bytes() == b"synthetic"
    assert json.loads(manifest.read_bytes()) == json.loads(capsys.readouterr().out)
    assert build.call_args.args[0] == synthetic_vl103_rom
    monkeypatch.setattr(cli, "validate_stock_image", Mock(return_value={"checked": True}))
    assert cli.main(["verify", str(source)]) == 0
    assert json.loads(capsys.readouterr().out)["verification"]["checked"]


@pytest.mark.parametrize("fault,reason", [
    ("size", "Expected"), ("crc", "CRC"), ("cave", "cave"),
    ("guard", "Hook"), ("digest", "SHA"), ("reference_crc", "CRC"),
])
def test_stock_validation_rejects_inconsistent_inputs(monkeypatch, synthetic_vl103_rom, fault, reason):
    from oh102_sw2 import patcher
    from oh102_sw2.crc import patch_vl103_crc

    data = bytearray(synthetic_vl103_rom)
    if fault == "size":
        data.pop()
    elif fault == "crc":
        data[-1] ^= 1
    elif fault in ("guard", "cave"):
        data[patcher.V7_SF_HPD2_HOOKS[0].offset if fault == "guard" else 0x7000] ^= 1
        patch_vl103_crc(data)
    elif fault == "reference_crc":
        monkeypatch.setattr(patcher, "STOCK_VL103_SHA256", hashlib.sha256(data).hexdigest())
        monkeypatch.setattr(patcher, "STOCK_VL103_CRC16_USB", -1)
    with pytest.raises(ValueError, match=reason):
        patcher.validate_stock_image(bytes(data), allow_synthetic=fault in ("cave", "guard"))


def test_missing_entry_label_stops_build(monkeypatch, synthetic_vl103_rom):
    from oh102_sw2 import patcher

    monkeypatch.setattr(patcher, "assemble", lambda *a, **kw: ({}, {}))
    with pytest.raises(ValueError, match="resolved"):
        patcher.build_v7_sf_hpd2(synthetic_vl103_rom, allow_synthetic=True)
