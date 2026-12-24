# Software architecture and trust boundaries

This model covers the Python toolkit and its V7-SF-HPD2 profiles. It assumes a trusted host, interpreter, working directory and reviewed release commit. A compromised administrator or device can falsify reads. Use the [hardware documentation](02-root-causes-and-architecture.md) for the physical architecture.

## Data flow

1. [The CLI](../src/oh102_sw2/cli.py) parses arguments. Offline `inspect` returns a JSON inventory of a 32 KiB bank or 512 KiB SPI image. `verify` checks stock identity and reports a failure for unexpected input. `build` uses the selected stock bank and can emit a local image and JSON manifest. See each subcommand's `--help` for inputs and output options. Treat the CLI as the supported interface.
2. [The analyzer](../src/oh102_sw2/spi_analyzer.py) separates image geometry from identity. [The patcher](../src/oh102_sw2/patcher.py) checks stock SHA-256, CRC, hook bytes and available space. Assembly has bounded output ranges. Synthetic fixtures exercise the algorithms in memory. A synthetic test result cannot authorize a hardware operation.
3. [The transport](../src/oh102_sw2/usb_spi.py) is the Windows hardware boundary. `dump` creates a double-read backup. `flash` and `restore` are destructive operations and can produce checkpoint logs. The CLI reports failures on stderr and returns a nonzero exit status. Logs may contain local paths and must remain private.
4. [CI](../.github/workflows/ci.yml) tests synthetic fixtures and isolated package installs. [Release builds](../.github/workflows/release.yml) run with read-only repository access. A separate tag-only job verifies the transferred checksums and signed subjects before publishing. Review the trusted tag, workflow and commit when [checking downloads](../SECURITY.md).

## Threats, controls and remaining risk

| Failure or threat | Control | Remaining risk |
|---|---|---|
| Wrong revision or tampered image | Stock digest, length, CRC and target reconstruction | CRC only detects accidental corruption. A known image cannot establish electrical compatibility. |
| Backup from a different unit | Preflight compares live and saved VL822 regions and checks device identity and protection state | Identical data cannot prove ownership. Keep the original backup offline. |
| Shared flash damaged by a write | Restrict bank writes to offsets 0x20000 through 0x2FFFF, verify reads and audit the full image | A failed final audit leaves the device state uncertain. |
| Interruption or misleading logs | Persist checkpoints before destructive work, track sequence numbers and protect input paths | A stale log is evidence of progress, never proof of final hardware state. |
| Startup deadlock or lost power | Verify the stock mirror before installing a modified primary bank, attempt rollback where supported | A CRC-valid hang can defeat fallback. USB recovery requires enumeration and working transport. |
| Untrusted contribution or package substitution | Protected main, CodeQL, pinned actions, hash-locked tools, signed checksums and CycloneDX inventory | A valid signature identifies the producer. It cannot rule out malicious upstream code or a compromised maintainer. |

## Incident response

Stop further writes on a mismatch. Preserve the original backup and last report separately. Avoid unplugging during an uncertain write. Seek qualified recovery assistance if communication is lost. External recovery depends on the board and flash remaining electrically sound. Report safety regressions [privately](../SECURITY.md). Reassess these controls when changing the CLI, transport, firmware profiles or publication workflow.

## Local diagnostic and log boundaries

`report` reads an existing regular file, up to 512 KiB plus one byte for length checking. It exports only the schema version, hardware assessment status and per-bank identity, CRC validity and erased-cave flag. It excludes paths, identifiers, digests, raw bytes and logs. Keep stderr private. Use a trusted local directory and review the output before sharing. No device operations or upload occur.

The last audit checkpoint allows one additional local persistence attempt after an I/O failure or interrupt. Neither attempt issues SPI operations. The previous atomic checkpoint can remain visible if both attempts fail or the process terminates. Treat an `in_progress` file as incomplete. Never infer an unchanged device or repeat a write based solely on that file.
