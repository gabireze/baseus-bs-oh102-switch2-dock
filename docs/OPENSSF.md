# OpenSSF Passing evidence map

Review date 2026-12-23. [Project assessment](https://www.bestpractices.dev/en/projects/18636) and [criteria](https://www.bestpractices.dev/en/criteria/0). The live assessment determines badge status. This map covers the 67 Passing items, including recommendations and scope exceptions.

## Basics and change control

| Criteria | Evidence and scope |
|---|---|
| description_good, interact, documentation_basics, documentation_interface | [README](../README.md), [CLI inputs and outputs](THREAT_MODEL.md) and subcommand help describe the intended device, setup, limits and results. |
| contribution, contribution_requirements, discussion, english | [English contribution process](../CONTRIBUTING.md), [issues](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues) and [pull requests](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/pulls). |
| floss_license, floss_license_osi, license_location | [Root MIT license](../LICENSE) and [package metadata](../pyproject.toml). Proprietary images excluded. |
| sites_https, maintained | HTTPS project and release links, [recent revisions](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/commits/main/) and [CI history](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/actions). A short history limits long-term observations. |
| repo_public, repo_track, repo_interim, repo_distributed | Public Git repository, commit authors and dates, intermediate PR commits and reviewed merge history. |
| version_unique, version_semver, version_tags, release_notes, release_notes_vulns | [Version tags](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/tags), [releases](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/releases) and [changelog](../CHANGELOG.md). Use major.minor.patch versions during initial 0.x development. Document publicly disclosed vulnerability fixes in release notes when applicable. |

## Reporting and quality

| Criteria | Evidence and scope |
|---|---|
| report_process, report_tracker, report_archive, report_responses, enhancement_responses | [Issues including closed reports](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues?q=is%3Aissue) and [report instructions](../CONTRIBUTING.md). The repository is younger than the two-month lower bound. No eligible reports were found. |
| vulnerability_report_process, vulnerability_report_private, vulnerability_report_response | [Private encrypted reporting](../SECURITY.md#4-report-a-vulnerability-privately) via GitHub over HTTPS. Recheck the six-month response history privately at each assessment. |
| build, build_common_tools, build_floss_tools | [Build commands](../CONTRIBUTING.md) use CPython, pip, build and setuptools. [CI](../.github/workflows/ci.yml) also exercises SDCC and uCsim. |
| test, test_invocation, test_most, test_continuous_integration | MIT-licensed [pytest suite](../tests/), [CI matrix](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/actions/workflows/ci.yml), Linux statement and branch reports. Hardware paths remain partially simulated. |
| test_policy, tests_are_added, tests_documented_added | [Contribution rules](../CONTRIBUTING.md) require tests with major changes. See [checkpoint fault matrix](../tests/test_checkpoint_fault_matrix.py) and [offline boundaries](../tests/test_offline_boundaries.py). |
| warnings, warnings_fixed, warnings_strict | Linux CI compiles sources with SyntaxWarning treated as an error. Triage warnings before merge. External tool warnings may still occur. |

## Security and analysis

| Criteria | Evidence and scope |
|---|---|
| know_secure_design, know_common_errors | Primary developer attestations required. [Threat model](THREAT_MODEL.md) explains controls, failure modes and assumptions. |
| crypto_published, crypto_call, crypto_floss, crypto_working, crypto_weaknesses | [Integrity helpers](../src/oh102_sw2/crc.py) use Python hashlib for SHA-256. CRC-16 checks accidental corruption. Release authentication uses GitHub attestations and Sigstore. |
| crypto_keylength, crypto_pfs, crypto_password_storage, crypto_random | The local toolkit has no encryption keys, key agreement, network sessions, password database or security-sensitive random generation. |
| delivery_mitm, delivery_unsigned | HTTPS distribution with [signed subject verification](../SECURITY.md) covering archives, inventory and checksums from 0.1.6. |
| vulnerabilities_fixed_60_days, vulnerabilities_critical_fixed, no_leaked_credentials | Review [advisories](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/security/advisories), Dependabot, secret scanning and maintainer knowledge. An empty dashboard alone cannot establish historical compliance. |
| static_analysis, static_analysis_common_vulnerabilities, static_analysis_fixed, static_analysis_often | GitHub CodeQL for Python and Actions is required on main. Check scan results before tagging. The rule covers integration and does not establish analysis of every historical commit. |
| dynamic_analysis, dynamic_analysis_unsafe, dynamic_analysis_enable_assertions, dynamic_analysis_fixed | [Hypothesis and Atheris](../fuzz/README.md), assertions in pytest and differential simulations. No physical device or instrumented memory-safety analysis of native 8051 execution. Keep that recommendation open. |

Review confirmed analysis findings promptly and prioritize exploitable and critical defects. Record a regression test and any public advisory in the release history. Revisit evidence as issue volume and contributor responsibilities change.

[Silver readiness and outstanding evidence](OPENSSF-SILVER.md)
