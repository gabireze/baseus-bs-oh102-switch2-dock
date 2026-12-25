# Contributing

Community test reports, hardware revision logs, Scenario 4 investigations, and ports to other `VIA Labs VL103` hubs are very welcome!

## Ground Rules

1. **Never commit or attach proprietary binaries** (`.bin`, `.rom`, `.cab`, vendor `.pdf` datasheets, or full stock ROM disassemblies).
2. **Never post personal identifiers** (USB serial numbers, Ethernet MAC addresses, or host-identifying dumps).
3. **Classify every technical claim honestly:**
   - **Physical Evidence** (measured directly on hardware / Switch 2 / TV / Windows / Linux),
   - **Static Analysis** (derived from inspecting ROM offsets/instructions),
   - **Simulation** (verified inside `Sim8051`), or
   - **Hypothesis** (unmeasured explanation pending USB-PD analyzer capture).
4. **Keep the test suite 100% offline and zero-dependency:** `pytest` must pass using synthetic in-memory ROMs with no vendor binaries or connected hardware.

## Helpful Reports You Can Open Right Now

- Confirming `V7-SF-HPD2` on **another Baseus BS-OH102 unit** (share `sw2-oh102 inspect` metadata only, Switch 2 OS version, TV/monitor model, and charger model).
- Testing **Windows 11 / macOS / Linux laptops with an external PD charger** plugged into PD-IN on `V7-SF-HPD2`.
- Measuring Ethernet throughput and USB keyboard recovery after sleep and over an hour in Switch 2 TV mode with each charger.
- Sharing **USB-PD analyzer captures (e.g., CY4500 / KM003C / FNB58)** of Scenario 4 (plugging Switch 2 while already locked → unlocking).
- Reporting **different Baseus BS-OH102 PCB/firmware revisions** (`sw2-oh102 inspect` output only).

## Reports and pull requests

[Choose a structured form](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues/new/choose) or review the [evidence and privacy rules](COMPATIBILITY.md). Use one issue per unit across both projects.

Use [GitHub Issues](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues) in English for reproducible bugs, feature requests and design discussions. Include the software version, expected outcome and a minimal synthetic example. Search closed issues first. Send security concerns through [private reporting](SECURITY.md) instead.

Fork the repository, create a topic branch and open a pull request against `main`. Explain the change, limitations and test results. Submit original work under the project MIT license. Every substantial feature must include new automated tests. Add a regression for a bug fix where practical. Keep firmware, device identifiers and raw logs out of the repository. Resolve review conversations and address compiler, test and analysis warnings before merge.

## Reproduce the offline checks

In a fresh CPython 3.12 environment at the repository root, run the following commands. No device is needed.

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-ci.txt -r requirements-coverage.txt
python -m pip install --no-deps --no-index --no-build-isolation -e .
python -W error::SyntaxWarning -m compileall -q -f src scripts tests fuzz
python -m coverage run --source=src --branch -m pytest -v
python -m coverage report --precision=2 --fail-under=90
python -m coverage report --include='*/crc.py' --fail-under=100
python -m build --no-isolation
python scripts/verify_dist_artifacts.py --dist-dir dist
python scripts/release_sbom.py dist
python scripts/release_sbom.py dist --check
```

The required Ubuntu 3.12 job measures combined statement and branch coverage across all of `src`, including the USB transport. CI requires at least 90% combined coverage, 90% of statements and 90% of branches. CRC coverage must remain at 100%. Increase floors as stable coverage improves. Review the JSON artifact for uncovered paths. The separate Linux differential suite requires SDCC and uCsim. Install those tools before running `REQUIRE_SDCC=1 pytest tests/test_sdcc_differential.py`. [Fuzzing](fuzz/README.md) has its own lock and required job. No transport or hardware coverage is implied by simulation.

Refresh the coverage lock with `uv pip compile --python-version 3.12 --python-platform x86_64-unknown-linux-gnu --generate-hashes --no-header --only-binary :all: --index-url https://pypi.org/simple --upgrade requirements-coverage.in -o requirements-coverage.txt`. Review all changes. Release builds use the separate CI lock.

## Workflow and dependency checks

Pull requests to main, main pushes and weekly runs use [security.yml](.github/workflows/security.yml). Run `actionlint` and `zizmor --offline --pedantic .github/workflows` with the versions in that workflow. When updating standalone tools, verify the Linux archive digests against upstream releases before replacing them.

In a fresh Python 3.12 Linux environment run the following from the repository root. This audit needs PyPI network access and is separate from offline tests.

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-security.txt
python -m pip check
python -I scripts/audit_locks.py
```

The audit includes pins for other platforms and interpreters, without installing the audited set. It checks published advisories, not unknown defects. Investigate failures before merging. Update affected inputs, regenerate locks and rerun tests. Refresh the audit tool lock as follows.

```sh
uv pip compile --python-version 3.12 --python-platform x86_64-manylinux_2_28 --generate-hashes --no-header --only-binary :all: --index-url https://pypi.org/simple --upgrade requirements-security.in -o requirements-security.txt
```
