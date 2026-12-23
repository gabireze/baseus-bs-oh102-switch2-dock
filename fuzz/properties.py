"""Synthetic properties. No device enumeration, command dispatch or input files."""
import unittest
from contextlib import redirect_stderr
from io import StringIO

from hypothesis import example, given, settings, strategies as st

from arithmetic import check_arithmetic
from oh102_sw2.asm8051 import encode_rel
from oh102_sw2.cli import build_parser
from oh102_sw2.crc import patch_vl103_crc, verify_vl103_crc
from oh102_sw2.patcher import validate_stock_image
from oh102_sw2.spi_analyzer import extract_vl103_slice, inspect_image

settings.register_profile("offline", max_examples=100, database=None,
                          deadline=None, print_blob=True)
settings.load_profile("offline")


class OfflineProperties(unittest.TestCase):
    @given(st.binary(max_size=17))
    @example(b"\xff\x00\x01")
    @example(bytes(range(17)))
    def test_arithmetic(self, data):
        check_arithmetic(data)

    @given(st.integers(512, 32000), st.integers(-256, 255))
    @example(512, -129)
    @example(512, -128)
    @example(512, 127)
    @example(512, 128)
    def test_relative_offset(self, pc, delta):
        if -128 <= delta <= 127:
            self.assertEqual(encode_rel(pc, pc + delta), delta % 256)
        else:
            with self.assertRaises(ValueError):
                encode_rel(pc, pc + delta)

    @given(st.binary(max_size=256), st.integers(0, 15))
    @example(b"123456789", 0)
    def test_crc_round_trip(self, payload, bit):
        image = bytearray(payload + b"\0\0")
        crc = patch_vl103_crc(image)
        self.assertEqual(image[:-2], payload)
        self.assertEqual(image[-2:], crc.to_bytes(2, "little"))
        self.assertEqual(verify_vl103_crc(bytes(image)), (True, crc, crc))
        image[-2 + bit // 8] ^= 1 << (bit % 8)
        self.assertFalse(verify_vl103_crc(bytes(image))[0])

    @given(st.integers(0, 524289).filter(lambda n: n not in (32768, 524288)))
    @example(32767)
    @example(32769)
    @example(524287)
    @example(524289)
    def test_unsupported_size(self, length):
        data = bytes(length)
        for fn in (inspect_image, extract_vl103_slice, validate_stock_image):
            with self.assertRaises(ValueError):
                fn(data)

    @given(st.integers(0, 32767), st.integers(1, 254))
    @example(0, 1)
    @example(32767, 254)
    def test_bank_isolation(self, index, value):
        image = bytearray(524288)
        image[0x20000 + index] = value
        image[0x28000 + index] = 255 - value
        for bank, marker in (("FW1", value), ("fw2", 255 - value)):
            expected = bytearray(32768)
            expected[index] = marker
            self.assertEqual(extract_vl103_slice(bytes(image), bank), expected)

    @given(st.text(alphabet="abcXYZ 09._-", min_size=1, max_size=32))
    @example("--help")
    def test_inspect_arguments_only(self, name):
        parser = build_parser()
        args = parser.parse_args(["inspect", "--", name])
        self.assertEqual((args.command, args.image), ("inspect", name))
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            parser.parse_args(["inspect", "--", name, "extra"])
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
