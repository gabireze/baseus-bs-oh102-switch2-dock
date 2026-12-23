"""Atheris entry point for the offline arithmetic model."""
import sys

import atheris

with atheris.instrument_imports():
    from arithmetic import check_arithmetic


if __name__ == "__main__":
    atheris.Setup(sys.argv, check_arithmetic)
    atheris.Fuzz()
