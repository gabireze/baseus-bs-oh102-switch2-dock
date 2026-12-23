# Security, Intellectual Property, and Hardware Safety Policy

## 1. Independent Community Research & Non-Affiliation

This repository is an independent, non-commercial interoperability and reverse-engineering project created to help owners of the **Baseus BS-OH102 (StarJoy 8-in-1 USB-C Hub)** and researchers working on `VIA Labs VL103` / `VL822` USB-C hubs.

It is **not affiliated with, endorsed by, or sponsored by** Nintendo, Baseus, VIA Labs, Realtek, ASIX Electronics, Puya Semiconductor, or Terminus Technology. All trademarks belong to their respective owners.

## 2. Intellectual Property Hygiene

- **No proprietary vendor firmware binaries** (`.bin`, `.rom`, `.cab`) are stored or distributed in this repository — neither stock VIA Labs firmware nor pre-built patched binaries.
- **No proprietary vendor PDFs or full stock ROM disassemblies** are redistributed here (datasheets are referenced by public URL only).
- All Python source code, 8051 assembly patches, simulator, test suites, and documentation are released under the [MIT License](LICENSE).
- To build `V7-SF-HPD2`, users must dump the SPI flash from **their own physical Baseus BS-OH102 hub**; the patcher verifies the exact stock `SHA-256` (`fedf2a43...`) and refuses any mismatched hardware/firmware revision.

## 3. Hardware Flashing Risk — Use Strictly at Your Own Risk

> **WARNING:** Flashing SPI NOR flash on a live USB-C hub carries an inherent risk of **permanently bricking the hub** if power is interrupted, USB drops mid-write, or your unit uses a different PCB revision, SPI chip, or firmware build.

- Every flash and Switch 2 (`23.6.0`) test in this repository was physically validated on the **author's own Baseus BS-OH102 unit** (`VL822 06D4` + `VL103 138.81.2.38` + `Puya P25Q40H` + Realtek `"Dp1.4"` FW `2.0`), across **7 consecutive physical flash cycles** (all passing on attempt #1).
- **No guarantee or warranty is offered for any other unit or future Switch 2 system software updates.**
- **Dual-bank `FW2` failover and recovery limits:** Mirroring the factory image into `FW2` (`0x28000–0x2FFFF`) protects against interrupted writes or CRC-16 mismatches in `FW1`, **not** against a CRC-valid firmware image that deadlocks after boot, USB drops during rollback, or loss of Billboard (`2109:8818`) enumeration. An external 3.3 V SPI programmer (e.g., 3.3 V-verified `CH341A` + SOIC-8 test clip) provides a USB-independent hardware recovery path, still subject to the electrical integrity of the PCB and SPI flash IC. Neither WinUSB recovery nor external SPI programming is an unconditional guarantee.

## 4. Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/security/advisories/new) for security issues or safety regressions that could cause an unintended write or device damage. Include the tool version, a minimal reproduction using synthetic data, expected behavior and observed behavior. Wait for coordinated disclosure before posting details publicly.

For non-sensitive compatibility questions, open a regular issue with the model and revision. Omit proprietary dumps, serial numbers, network identifiers and personal paths from all reports.

## 5. Supply chain checks

- Dependency Review checks proposed changes for high and critical advisories, including development dependencies. Dependabot checks Python requirements and Actions monthly.
- Pin each action to a full upstream commit SHA and retain its release tag in a comment. Keep checkout credentials disabled.
- OpenSSF Scorecard runs weekly and on demand. Review the Actions job summary. The workflow does not submit results to the Scorecard API.
- Create version tags from commits already merged into main. The build job tests and verifies packages with read-only access. Only the tag-triggered publishing job can attest and publish them.
