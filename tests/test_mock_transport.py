"""Exercise the transport boundary exclusively through synthetic functions."""
import ctypes
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from oh102_sw2 import usb_spi as spi


@pytest.fixture
def native(monkeypatch):
    kernel, usb = Mock(), Mock()
    kernel.CreateFileW.return_value = 42
    usb.WinUsb_Initialize.return_value = True

    def descriptor(handle, index, dest):
        dest[:6] = bytes.fromhex("090400000011")
        return True

    usb.WinUsb_QueryInterfaceSettings.side_effect = descriptor
    # Only the module under test sees the fake platform, DLLs and subprocess.
    monkeypatch.setattr(spi, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(spi, "subprocess", Mock())
    monkeypatch.setattr(spi, "c", SimpleNamespace(
        **{k: getattr(ctypes, k) for k in ("c_void_p", "c_ubyte", "byref", "POINTER")},
        WinDLL=lambda name, **kw: {"kernel32.dll": kernel, "winusb.dll": usb}[name],
        WinError=lambda code: "synthetic error", get_last_error=lambda: 1,
    ))
    return kernel, usb


@pytest.mark.parametrize("service,revision", [("WinUSB", "06D4"), ("other", "06D4"), ("WINUSB", "FFFF")])
def test_discovery_checks_parent_and_driver(native, service, revision):
    spi.subprocess.check_output.return_value = json.dumps(dict(
        instance_id=r"USB\VID_2109&PID_8818\TEST", service=service,
        parent_hwids=["VID_2109&PID_2822&REV_" + revision])).encode()
    if service == "WinUSB":
        info = spi.discover_billboard_device()
        assert info.parent_verified_rev_06d4
        assert "#TEST#" in info.device_path
    else:
        with pytest.raises(spi.SafetyViolationError):
            spi.discover_billboard_device()


@pytest.mark.parametrize("failure", ["open", "initialize", "query", "wrong_class", "interrupt", "body"])
def test_release_only_acquired_handles(native, failure):
    kernel, usb = native
    query = usb.WinUsb_QueryInterfaceSettings
    if failure == "open":
        kernel.CreateFileW.return_value = ctypes.c_void_p(-1).value
    elif failure == "initialize":
        usb.WinUsb_Initialize.return_value = False
    elif failure in ("query", "wrong_class"):
        query.side_effect = None
        query.return_value = failure == "wrong_class"
    elif failure == "interrupt":
        query.side_effect = KeyboardInterrupt
    expected = dict(wrong_class=spi.SafetyViolationError, interrupt=KeyboardInterrupt, body=ValueError)
    device = spi.GuardedWinUsbSpi("fake")
    with pytest.raises(expected.get(failure, OSError)):
        with device:
            raise ValueError("body")
    assert device.u is device.h is None
    assert kernel.CloseHandle.call_count == int(failure != "open")
    assert usb.WinUsb_Free.call_count == int(failure not in ("open", "initialize"))


@pytest.mark.parametrize("direction", ["in", "out"])
@pytest.mark.parametrize("fault", ["short", "failed"])
def test_bad_transfer(native, direction, fault):
    native[1].WinUsb_ControlTransfer.return_value = fault == "short"
    with spi.GuardedWinUsbSpi("fake") as device:
        with pytest.raises(RuntimeError if fault == "short" else OSError):
            if direction == "in":
                device.read_sr2()
            else:
                device._ctrl_out(b"\x40" + bytes(7), b"x")


def test_simulated_transfers_and_write_boundaries(native):
    packets = []
    status = iter([2, 1, 0, 2, 0])

    def transfer(handle, setup, buf, length, actual, reserved):
        raw = bytes(setup)
        assert setup.wLength == length
        if raw[0] == 0xC0:
            if raw[2] == 5:
                buf[0] = next(status)
            elif raw[2] == 3:
                buf[:] = bytes([raw[5]]) * length
            elif raw[2] == 0x9F:
                buf[:] = bytes.fromhex("85601300")
        packets.append((raw, bytes(buf) if length else b""))
        actual._obj.value = length
        return True

    native[1].WinUsb_ControlTransfer.side_effect = transfer
    with spi.GuardedWinUsbSpi("fake") as device:
        assert device.read_jedec() == bytes.fromhex("85601300")
        assert device.read_sr2() == 0
        assert device.read_range(0, 128) == bytes(64) + b"\x40" * 64
        assert device.erase_4k_guarded(0x20000)[0] == 2
        assert device.program_64_guarded(0x2FFC0, b"A" * 64)[0] == 1
        assert [(raw[2:6], payload) for raw, payload in packets if raw[0] == 0x40] == [
            (bytes.fromhex("06000000"), b""), (bytes.fromhex("20020000"), b""),
            (bytes.fromhex("06000000"), b""), (bytes.fromhex("0202ffc0"), b"A" * 64),
        ]
        count = len(packets)
        assert device.program_64_guarded(0x20000, b"\xff" * 64) == (0, 0.0)
        with pytest.raises(spi.SafetyViolationError):
            device.erase_4k_guarded(0x30000)
        with pytest.raises(spi.SafetyViolationError):
            device.program_64_guarded(0x1FFC0, bytes(64))
        for start, size in [(1, 64), (0, 63), (-64, 64), (0, -64), (0x7FFC0, 128)]:
            with pytest.raises(ValueError):
                device.read_range(start, size)
        with pytest.raises(ValueError):
            device.read_64(1)
        assert len(packets) == count


def test_busy_and_missing_latch(native):
    with spi.GuardedWinUsbSpi("fake") as device:
        device.read_sr1 = Mock(return_value=1)
        device._ctrl_out = Mock()
        with pytest.raises(RuntimeError, match="WREN"):
            device.erase_4k_guarded(0x20000)
        device._ctrl_out.assert_called_once()
        with pytest.raises(RuntimeError, match="timeout"):
            device._wait_wip(timeout_s=-1)


def test_identical_short_reads_are_not_a_backup():
    fake = Mock()
    fake.read_jedec.return_value = b"bad"
    with pytest.raises(spi.SafetyViolationError, match="JEDEC"):
        spi.read_and_verify_double_dump(fake)
    fake.read_range.assert_not_called()
    fake.read_jedec.return_value = spi.EXPECTED_JEDEC_P25Q40H
    fake.read_range.return_value = bytes(64)
    with pytest.raises(spi.SafetyViolationError, match="Incomplete"):
        spi.read_and_verify_double_dump(fake)


def test_refuse_bad_bank_before_access():
    fake = Mock()
    for offset, length in [(0, 32768), (0x20000, 0), (0x28000, 32768)]:
        with pytest.raises(spi.SafetyViolationError):
            spi.write_vl103_bank_verified(fake, offset, bytes(length), "test")
    assert not fake.mock_calls
