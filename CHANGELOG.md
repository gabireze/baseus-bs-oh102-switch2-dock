# Changelog

All notable changes to `baseus-bs-oh102-switch2-dock` (`sw2-oh102`) are documented in this file.

## Unreleased

## [0.1.7] - 2026-12-24

- Publish research methods, compatibility reports, issue forms and clean documentation URLs. Firmware profiles remain unchanged.

- Add an offline `report` command with a restricted JSON schema and exclusive file creation.
- Retry a failed final audit checkpoint once without repeating device operations. Preserve the original exception during rollback.
- Reject incomplete double reads and out-of-bounds ranges. Release handles if USB interface validation fails.
- Require 90% combined, statement and branch coverage across all source files. Extend simulated transport, failure and SDCC/uCsim tests.

## [0.1.6] - 2026-12-23

- Report branch coverage, require the offline fuzz job and document release trust boundaries.
- Include a CycloneDX file inventory in checksums and signed provenance. Firmware inputs and output profiles are unchanged.
- Security fixes for disclosed vulnerabilities in this release: none.

- Add [offline fuzzing](fuzz/README.md) with Hypothesis and Atheris for synthetic inputs.

- Lock Python CI tools with hashes, add code ownership and verify signed SLSA provenance before publishing immutable releases.

- Pin GitHub Actions and the CI build frontend, separate publication permissions from builds, and add dependency review and weekly OpenSSF Scorecard checks.
- Document private vulnerability reporting.

- Document seven host-reported power menus and separate available power, system input and battery charge rate.
- Clarify Samsung HDR and HDMI audio results, resume intervals and network benchmark limits. Correct the display summary annotation while preserving measurements.
- Add eight offline tests against published evidence. Firmware, build inputs and runtime code are unchanged.

## [0.1.5] - 2026-12-21

Maintenance, monotonic audit-sequencing, and fault-injection testing release. No firmware, 8051 assembly, hook, offset, USB-PD, or CRC changes were made; the generated `V7-SF-HPD2` firmware image remains **100% bit-for-bit identical** to the physically validated `v0.1.0` through `v0.1.4` image (`CRC-16/USB 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`).

### Fixed
- **Eliminated `checkpoint_sequence` reuse after interrupted `os.replace()`:** Added `_reconcile_persisted_checkpoint()` to inspect the local destination JSON whenever an atomic write fails or is interrupted. If the candidate sequence was already promoted on disk, it is kept as confirmed; if the previous checkpoint is intact (or absent for sequence 0), no artificial increment occurs; if disk state is ambiguous (corrupted JSON, unreadable file, different `operation_id`, or secondary interrupt during reconciliation), the candidate number is reserved internally so a sequence number is never reused (preferring a documented gap over reuse). Also propagated `initial_checkpoint_sequence` from CLI init checkpoints into `flash_vl103_guarded()` so CLI and internal checkpoints form a single strictly increasing sequence per `operation_id`.
- **Bounded telemetry-only retry on final persistence `KeyboardInterrupt`:** When the first `Ctrl+C` occurs during final persistence after Stage 4 verification has already succeeded in memory, `flash_vl103_guarded()` preserves `hardware_operation_completed: true`, `final_audit_status: "passed"`, and the verified `final_known_state`, records `status: "interrupted"`, `failed_stage: "finalize"`, and `telemetry_interrupted: true`, performs at most **one** bounded telemetry-only persistence retry (zero SPI operations, no loops/recursion), and still propagates `KeyboardInterrupt` (CLI exit code `130`).

### Verification
- Expanded offline test suite from 63 to **172 passing tests** (+109 new tests, exclusively on virtual SPI memory):
  - Integrated a deterministic **96-scenario fault-injection matrix** (`tests/test_checkpoint_fault_matrix.py`: 4 flows `flash`/`restore`/`rollback`/`rollback_ok` x 8 checkpoints x 3 fault types `before_io`/`before_kbd`/`after_kbd`).
  - Added Group A reconciliation edge-case tests, Group B bounded-retry cap and CLI monotonic sequence tests, and Group C abrupt `os._exit()` subprocess tests around `os.replace()` and final retry.
- Confirmed **0 of 8 failures** on the unmodified independent audit (`auditar-checkpoint-013.py`) and **0 sequence reuses across all 192 scenarios** (96 per repository) in the independent fault-injection matrix (`56 -> 0`).
- Verified unchanged deterministic firmware hashes against stock `VL103 138.81.2.38` (`CRC 0x6111`):
  - `V7-SF-HPD2`: `CRC 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`
  - Full `512 KiB` SPI (`FW1=V7-SF-HPD2`, `FW2=Stock`): `SHA-256 6a3f65d15f54bb384d93a91e8a0ad60176bec5ba8e2cea1c0ba97ddc43a7494d`

## [0.1.4] - 2026-12-21

Maintenance and intermediate-checkpoint interruption-safety release. No firmware, 8051 assembly, hook, offset, USB-PD, or CRC changes were made; the generated `V7-SF-HPD2` firmware image remains **100% bit-for-bit identical** to the physically validated `v0.1.0` / `v0.1.1` / `v0.1.2` / `v0.1.3` image (`CRC-16/USB 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`).

### Fixed
- **Prevented swallowed `KeyboardInterrupt` during intermediate checkpoints:** Separated ordinary telemetry I/O errors (`except Exception`) from voluntary `Ctrl+C` (`except KeyboardInterrupt`) in `_persist_report_safely()` via an explicit `suppress_interrupt` context flag (default `False`).
  - **Safe cancellation after `FW2` verification:** Pressing `Ctrl+C` during the post-`FW2` checkpoint now halts cleanly before `FW1` (`status: "interrupted"`, `failed_stage: "stage2_fw2_stock_mirror"`, `final_known_state: "fw2_stock_verified_fw1_unchanged"`, zero operations on `FW1`, CLI exit code `130`).
  - **Safe cancellation before optional `FW2` clear during `restore --clear-fw2`:** Pressing `Ctrl+C` during the post-`FW1` restore checkpoint now halts cleanly before `stage3b_fw2_clear` (`status: "interrupted"`, `failed_stage: "stage3_fw1_flash"`, `final_known_state: "fw1_stock_verified_fw2_preserved"`, `FW2` preserved intact, CLI exit code `130`).
- **Context-aware `finally:` and rollback teardown:** `suppress_interrupt=True` is now used only when an exception or primary `KeyboardInterrupt` is already in flight (preventing secondary interrupts or disk failures from masking the primary error or entering recursive writes), while a first `KeyboardInterrupt` during final success persistence still propagates without discarding Stage 4 verification evidence.
- **Post-replace temp cleanup guard:** `_persist_report_atomic()` tracks `replaced` so a post-`os.replace()` interrupt never attempts to unlink an already-promoted temp file.

### Verification
- Expanded offline test suite from 46 to **63 passing tests** (+17 new tests), permanently incorporating all independent Codex audit scenarios (`mandatory_io`, `optional_kbd`, `restore_kbd`, `fw1_program_kbd`), `KeyboardInterrupt` across every checkpoint boundary, combined double-interrupt/rollback/storage-failure tests, fine-grained `fsync`/`replace` atomicity tests, and isolated CLI subprocess exit-code `130` tests.
- Confirmed **0 of 8 failures** on the unmodified independent audit suite (`auditar-checkpoint-013.py`).
- Verified unchanged deterministic firmware hashes against stock `VL103 138.81.2.38` (`CRC 0x6111`):
  - `V7-SF-HPD2`: `CRC 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`
  - Full `512 KiB` SPI (`FW1=V7-SF-HPD2`, `FW2=Stock`): `SHA-256 6a3f65d15f54bb384d93a91e8a0ad60176bec5ba8e2cea1c0ba97ddc43a7494d`

## [0.1.3] - 2026-12-21

Maintenance, transactional checkpoint, and interruption-safety release. No firmware, assembly, hook, offset, or CRC changes were made; the generated `V7-SF-HPD2` firmware image remains **100% bit-for-bit identical** to the physically validated `v0.1.0` / `v0.1.1` / `v0.1.2` image (`CRC-16/USB 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`).

### Fixed
- **Mandatory transactional checkpoints between independent destructive stages:** Replaced the single global `not destructive_write_started` gate with explicit per-transition mandatory checkpoints before `stage2_fw2_stock_mirror`, before `stage3_fw1_flash` (both after writing `FW2` and when `FW2` was already stock, plus `restore`), and before optional `stage3b_fw2_clear`. If `--log` storage fails at any of these safe boundaries, the operation aborts with `SafetyViolationError`, leaves the next bank completely untouched, and preserves an accurate `final_known_state` (`fw2_stock_verified_fw1_unchanged` or `fw1_stock_verified_fw2_preserved`) instead of allowing an untracked bank write.
- **Explicit `KeyboardInterrupt` handling (`Ctrl+C`):** Added dedicated `except KeyboardInterrupt` handlers across CLI initialization (`cli_init_read_files`, `cli_init_winusb_open`), validation, preflight, `FW2` write/verify, `FW1` write/verify, `restore`, optional `FW2` clear, emergency rollback, and Stage 4 audit. Interrupts now record `status: "interrupted"`, `interruption_type: "KeyboardInterrupt"`, exact `failed_stage`, non-empty `original_error`, and conservative `final_known_state` (never leaving `status: "in_progress"` alongside a populated `finished_at_utc`), re-raise `KeyboardInterrupt` from Python APIs, exit with code `130` from the CLI, and never start automatic destructive writes on `Ctrl+C`.

### Operational Reliability & Telemetry
- **Non-blocking emergency rollback:** Emergency `FW1` rollback after a mid-write error continues to execute even if log storage fails.
- **Backward-compatible telemetry metadata:** Added `active_stage`, `destructive_write_started`, `checkpoint_sequence`, `last_checkpoint_at_utc`, `interruption_type`, and `logging_errors` to JSON checkpoints and final reports.

### Verification
- Expanded offline test suite from 37 to **46 passing tests**, adding Groups A, B, and C regression tests covering inter-bank checkpoint failures (transient and permanent), `KeyboardInterrupt` at every stage (including during rollback and combined with disk failures), `SystemExit` non-interference, and combined subprocess (`os._exit` + tracing virtual SPI) tests.
- Verified unchanged deterministic firmware hashes against stock `VL103 138.81.2.38` (`CRC 0x6111`):
  - `V7-SF-HPD2`: `CRC 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`
  - Full `512 KiB` SPI (`FW1=V7-SF-HPD2`, `FW2=Stock`): `SHA-256 6a3f65d15f54bb384d93a91e8a0ad60176bec5ba8e2cea1c0ba97ddc43a7494d`

## [0.1.2] - 2026-12-21

Operational safety, atomic checkpoint telemetry, and API-hardening release. The generated `V7-SF-HPD2` firmware image remains **100% bit-for-bit identical** to the physically validated `v0.1.0` / `v0.1.1` image (`CRC-16/USB 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`).

### Fixed
- **Accurate `final_known_state` on `FW2` and post-write interruptions:** `flash_vl103_guarded()` now transitions `final_known_state` to an explicit uncertain state and saves an atomic checkpoint **before** every destructive SPI operation (`stage2_fw2_stock_mirror`, `stage3_fw1_flash`, rollback, `stage3b_fw2_clear`), and marks `stage4_full_512k_audit` failures as `post_write_audit_failed_do_not_unplug`. Partial writes to `FW2` or `FW1` can no longer be reported as `unmodified_before_write`.
- **Pre-flash CLI initialization logging:** `sw2-oh102 flash` and `sw2-oh102 restore` now persist structured JSON failure reports (`status: "failed_before_flash"`, `failed_stage: "cli_init_read_files"` or `"cli_init_winusb_open"`) if reading input files, discovering Billboard `2109:8818`, or opening WinUSB fails before entering `flash_vl103_guarded()`.

### Security & Operational Reliability
- **Atomic JSON checkpoint persistence:** Log files are written to a same-directory temporary file, flushed, `os.fsync()`'d, and promoted with `os.replace()`, preserving the last valid checkpoint on write failure or abrupt process termination.
- **Preventive pre-write abort on unavailable `--log`:** If `--log` is requested and the destination is unavailable or unwritable before the first destructive SPI operation, flashing aborts preventively with `SafetyViolationError` and zero SPI writes.
- **Input-file overwrite protection for `--log`:** `assert_log_path_safe()` refuses any `--log` path pointing to a directory or resolving to the same target as `--backup` or `--image` (including relative paths, case-equivalent Windows paths, and symlinks).
- **Removed `approved_targets` from public Python API:** `flash_vl103_guarded()` no longer exposes an `approved_targets` override parameter; both CLI and public Python API strictly verify `V7-SF-HPD2` rebuilt from the stock `VL103 138.81.2.38` slice.
- **Richer progress telemetry:** All checkpoints and final reports now include `operation_id` (UUID v4), `tool_version`, `started_at_utc`, `updated_at_utc`, `finished_at_utc`, `last_completed_stage`, `last_verified_region`, and `final_audit_status`.

### Verification
- Expanded offline test suite from 29 to **37 passing tests**, adding interruption tests for every stage (`cli_init_*`, `stage1_preflight`, `stage2_fw2_stock_mirror`, `stage3_fw1_flash`, `stage3b_fw2_clear`, `stage4_full_512k_audit`), `--log` collision/unavailability tests, `approved_targets` removal test, `finally:` disk-failure preservation test, and abrupt subprocess termination (`os._exit`) tests on virtual SPI memory.
- Verified unchanged deterministic firmware hashes against stock `VL103 138.81.2.38` (`CRC 0x6111`):
  - `V7-SF-HPD2`: `CRC 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`
  - Full `512 KiB` SPI (`FW1=V7-SF-HPD2`, `FW2=Stock`): `SHA-256 6a3f65d15f54bb384d93a91e8a0ad60176bec5ba8e2cea1c0ba97ddc43a7494d`

## [0.1.1] - 2026-12-21

Maintenance, packaging reliability, and flashing-safety hardening release. The generated `V7-SF-HPD2` firmware image is **100% bit-for-bit identical** to the physically validated `v0.1.0` image (`CRC-16/USB 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`).

### Fixed
- **Wheel and sdist packaging:** Bundled `baseus_v7_sf_hpd2.asm` inside `src/oh102_sw2/asm/` as package data loaded via `importlib.resources` (with `MANIFEST.in` and `[tool.setuptools.package-data]`). Built `.whl` and `.tar.gz` packages now work outside a git checkout without `FileNotFoundError`.
- **Failure and rollback report persistence:** `flash_vl103_guarded()` now persists structured JSON telemetry inside a `finally:` block (`status`, `failed_stage`, `original_error`, `rollback_attempted`, `rollback_succeeded`, `rollback_report`, `secondary_rollback_error`, `final_known_state`). Secondary errors while saving the JSON report never mask the original flashing exception.

### Security & Safety
- **Strict approved-image SHA-256 verification before flashing:** `flash_vl103_guarded()` now deterministically rebuilds `V7-SF-HPD2` from the verified stock `VL103 138.81.2.38` slice and requires the target image bytes to match the exact approved `SHA-256` before writing to SPI flash. Arbitrary CRC-valid binaries are unconditionally rejected.
- **Revised hardware recovery statements:** Updated `README.md`, `SECURITY.md`, `docs/04-step-by-step-guide.md`, `docs/08-full-research-journey.md`, `docs/10-spi-canary-and-recovery.md`, and `site/index.html` to clarify that neither dual-bank `FW2` failover, WinUSB rollback, nor an external 3.3 V SPI programmer (`CH341A` + SOIC-8 clip) is an unconditional guarantee of recovery (external SPI recovery remains subject to PCB and flash electrical integrity).

### Verification & CI
- Added offline unit tests covering `importlib.resources` assembly sync, rejection of arbitrary CRC-valid images, Stage 3 failure + successful rollback telemetry, Stage 3 failure + failed rollback preserving both errors, and unwritable `--log` paths never masking the original exception.
- Upgraded GitHub Actions CI and Release workflows to test editable installs, built `.whl` packages, and built `.tar.gz` source distributions inside isolated virtual environments outside the repository directory.
- Verified unchanged deterministic firmware hashes against stock `VL103 138.81.2.38` (`CRC 0x6111`):
  - `V7-SF-HPD2`: `CRC 0x2076`, `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d`

## [0.1.0] - 2026-12-21

Initial public release of the hardware-validated `V7-SF-HPD2` Switch 2 (`23.6.0`) 4K@60Hz HDR10 patcher, 7-iteration physical campaign logs, zero-dependency 8051 assembler/simulator, guarded dual-bank WinUSB SPI flasher, and 10 technical guides.
