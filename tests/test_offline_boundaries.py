"""Input boundaries that do not require a transport."""
import pytest

from oh102_sw2.cli import main
from oh102_sw2.crc import patch_vl103_crc, verify_vl103_crc
from oh102_sw2.spi_analyzer import extract_vl103_slice, inspect_image


@pytest.mark.parametrize("length", [0, 1])
def test_crc_requires_two_bytes(length):
    buf = bytearray(length)
    with pytest.raises(ValueError, match="too short"):
        patch_vl103_crc(buf)
    assert buf == bytes(length)
    with pytest.raises(ValueError, match="too short"):
        verify_vl103_crc(bytes(buf))


@pytest.mark.parametrize("size", [32767, 32769, 524287, 524289])
def test_invalid_geometry(size):
    data = bytes(size)
    for inspect in (extract_vl103_slice, inspect_image):
        with pytest.raises(ValueError, match="Unsupported image size"):
            inspect(data)


def test_invalid_bank():
    with pytest.raises(ValueError, match="Unknown bank"):
        extract_vl103_slice(bytes(524288), "fw3")


def test_cli_rejects_empty_file(tmp_path, capsys):
    path = tmp_path / "empty"
    path.touch()
    assert main(["inspect", str(path)]) == 1
    out, err = capsys.readouterr()
    assert not out and "Unsupported image size" in err
