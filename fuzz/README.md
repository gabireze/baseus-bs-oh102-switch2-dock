# Offline fuzzing

Pull requests to main, pushes to main and manual runs check six Hypothesis properties
and run 5,000 Atheris iterations on Linux with Python 3.12. Thursday runs use
100,000 iterations. A timeout or a property failure fails the job.

Hypothesis checks CRC round trips, relative offsets, unsupported lengths, bank
isolation, argument parsing and arithmetic. The parser never dispatches a command.
Atheris varies up to eight immediate arithmetic or logic operations. The simulator
executes at most nine instructions including the initial load. Python supplies
the expected accumulator and program counter. All data is synthetic and stays
outside the release package. Never supply a device dump as a seed.

## Reproduce on Linux

Run from the repository root with a fresh Python 3.12 virtual environment.

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-fuzz.txt
export PYTHONPATH=src
python fuzz/properties.py
corpus=$(mktemp -d)
python -c 'import pathlib, sys; pathlib.Path(sys.argv[1], "arithmetic").write_bytes(bytes(range(17)))' "$corpus"
timeout 300s python fuzz/fuzz_arithmetic.py "$corpus" -runs=5000 -max_len=17 -timeout=10 -rss_limit_mb=1024
```

For Hypothesis, copy the minimized example from the log into a permanent
`@example` regression. For Atheris, if a reproducer was emitted, download the
seven-day artifact and pass its extracted file as the sole argument to
`python fuzz/fuzz_arithmetic.py`. Convert confirmed cases to synthetic arithmetic
examples in `properties.py`. Keep generated corpora out of Git.

Refresh the isolated lock after reviewing dependency updates.

```sh
uv pip compile --universal --python-version 3.12 --generate-hashes --no-header --only-binary :all: --index-url https://pypi.org/simple --upgrade requirements-fuzz.in -o requirements-fuzz.txt
```
