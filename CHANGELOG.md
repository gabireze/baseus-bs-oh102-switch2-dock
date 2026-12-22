# Changelog

All notable changes to `baseus-bs-oh102-switch2-dock` (`sw2-oh102`) are documented in this file.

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
