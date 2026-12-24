# Security, Intellectual Property, and Hardware Safety Policy

## 1. Independent Community Research & Non-Affiliation

This repository is an independent, non-commercial interoperability and reverse-engineering project created to help owners of the **Baseus BS-OH102 (StarJoy 8-in-1 USB-C Hub)** and researchers working on `VIA Labs VL103` / `VL822` USB-C hubs.

It is **not affiliated with, endorsed by, or sponsored by** Nintendo, Baseus, VIA Labs, Realtek, ASIX Electronics, Puya Semiconductor, or Terminus Technology. All trademarks belong to their respective owners.

## 2. Intellectual Property Hygiene

- **No proprietary vendor firmware binaries** (`.bin`, `.rom`, `.cab`) are stored or distributed in this repository - neither stock VIA Labs firmware nor pre-built patched binaries.
- **No proprietary vendor PDFs or full stock ROM disassemblies** are redistributed here (datasheets are referenced by public URL only).
- All Python source code, 8051 assembly patches, simulator, test suites, and documentation are released under the [MIT License](LICENSE).
- To build `V7-SF-HPD2`, users must dump the SPI flash from **their own physical Baseus BS-OH102 hub**; the patcher verifies the exact stock `SHA-256` (`fedf2a43...`) and refuses any mismatched hardware/firmware revision.

## 3. Hardware Flashing Risk - Use Strictly at Your Own Risk

> **WARNING:** Flashing SPI NOR flash on a live USB-C hub carries an inherent risk of **permanently bricking the hub** if power is interrupted, USB drops mid-write, or your unit uses a different PCB revision, SPI chip, or firmware build.

- Every flash and Switch 2 (`23.6.0`) test in this repository was physically validated on the **author's own Baseus BS-OH102 unit** (`VL822 06D4` + `VL103 138.81.2.38` + `Puya P25Q40H` + Realtek `"Dp1.4"` FW `2.0`), across **7 consecutive physical flash cycles** (all passing on attempt #1).
- **No guarantee or warranty is offered for any other unit or future Switch 2 system software updates.**
- **Dual-bank `FW2` failover and recovery limits:** Mirroring the factory image into `FW2` (`0x28000-0x2FFFF`) protects against interrupted writes or CRC-16 mismatches in `FW1`, **not** against a CRC-valid firmware image that deadlocks after boot, USB drops during rollback, or loss of Billboard (`2109:8818`) enumeration. An external 3.3 V SPI programmer (e.g., 3.3 V-verified `CH341A` + SOIC-8 test clip) provides a USB-independent hardware recovery path, still subject to the electrical integrity of the PCB and SPI flash IC. Neither WinUSB recovery nor external SPI programming is an unconditional guarantee.

## 4. Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/security/advisories/new) for security issues or safety regressions that could cause an unintended write or device damage. Include the tool version, a minimal reproduction using synthetic data, expected behavior and observed behavior. Wait for coordinated disclosure before posting details publicly.

For non-sensitive compatibility questions, open a regular issue with the model and revision. Omit proprietary dumps, serial numbers, network identifiers and personal paths from all reports.

## 5. Supply chain checks

- Dependency Review checks proposed changes for high and critical advisories, including development dependencies. Dependabot checks Python requirements and Actions monthly.
- Pin each action to a full upstream commit SHA and retain its release tag in a comment. Keep checkout credentials disabled.
- OpenSSF Scorecard runs weekly and on demand. Review the Actions job summary. The workflow does not submit results to the Scorecard API.
- Create version tags from commits already merged into main. The build job tests and verifies packages with read-only access. Only the tag-triggered publishing job can attest and publish them.
- Main requires CodeQL analysis and resolution of review conversations. CODEOWNERS routes review requests to the maintainer. Independent approval is optional.

### Updating build tools

Edit `requirements-ci.in` and regenerate the lock with uv (initially 0.10.9).

```sh
uv pip compile --universal --python-version 3.10 --generate-hashes --no-header --only-binary :all: --index-url https://pypi.org/simple --upgrade requirements-ci.in -o requirements-ci.txt
```

Review every version and hash change, including transitive dependencies. CI accepts wheels with matching hashes only. Local package builds use those installed tools with build isolation disabled. The wheel and source archive are tested in separate virtual environments.

### Verifying releases from v0.1.6

The publisher verifies all four signed subjects before uploading to a draft. Publication makes the release assets immutable. Earlier releases retain their original assets. If upload fails, inspect the draft before retrying. Correct an already published release with a new version.

Download the six assets into an empty directory. Set `TAG` to the release tag and `COMMIT` to the full expected commit SHA from the reviewed history. Run with GitHub CLI and GNU coreutils.

```sh
set -eu
repo=gabireze/baseus-bs-oh102-switch2-dock
for file in *.whl *.tar.gz sbom.cdx.json SHA256SUMS.txt; do
  gh attestation verify "$file" --repo "$repo" --bundle provenance.sigstore.json \
    --signer-workflow "$repo/.github/workflows/release.yml" --deny-self-hosted-runners \
    --source-ref "refs/tags/${TAG:?}" --source-digest "${COMMIT:?}"
done
sha256sum --check --strict SHA256SUMS.txt
```

The Sigstore bundle contains the verification material. `provenance.intoto.jsonl` exports the same signed DSSE envelope for inspection. Use the bundle to authenticate the files.

The [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) inventory covers both archive hashes and each file in the installed wheel archive. The runtime graph has no external Python packages. Optional development tools, the Python interpreter, OS libraries and hardware are outside this scope. See the [trust boundaries and recovery limits](docs/THREAT_MODEL.md).
