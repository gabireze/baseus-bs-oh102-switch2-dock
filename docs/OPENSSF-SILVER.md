# OpenSSF Silver readiness

Reviewed 2026-12-25 against the [official Silver criteria](https://www.bestpractices.dev/en/criteria/1) using v0.1.7 and the proposed CI controls. This is a repository audit only. No badge submission or maintainer attestations.

Of 55 criteria, 21 have supporting evidence, 11 have partial evidence, 8 have gaps, 7 need review and 8 may be inapplicable. These are working classifications, not a score. The official form distinguishes requirements from recommendations and determines when exclusions are permitted.

## Priorities

1. Agree on roles, decision rules, conduct and continuity with the maintainer. Keep access details private.
2. Publish the twelve-month scope, select coding standards and automate checks for them.
3. Prove repeatable packaging, connect security requirements to tests and assess memory safety at native boundaries.

## Analysis coverage

Both Python and Actions had CodeQL analysis on each of the 11 most recent first-parent main commits through v0.1.7. This sample excludes side branches and does not predict the Scorecard result. GitHub default setup now uses the [extended suite](https://docs.github.com/en/code-security/code-scanning/managing-your-code-scanning-configuration/codeql-query-suites) with weekly scans. The validation run succeeded with no open CodeQL alerts at review. Review new findings for false positives. Repository settings are external to Git.

The [security workflow](../.github/workflows/security.yml) checks Actions and hashed Python locks independently. See [maintenance instructions](../CONTRIBUTING.md#workflow-and-dependency-checks).

## Evidence inventory

| Criterion | Assessment | Evidence or next action |
|---|---|---|
| achieve_passing | Evidence | [Passing assessment](https://www.bestpractices.dev/en/projects/18636). Recheck before submission. |
| contribution_requirements | Partial | [Contribution rules](../CONTRIBUTING.md) specify tests and licensing. Add language conventions. |
| dco | Gap | Original work is requested. No formal rights attestation identified. |
| governance | Gap | Document decision authority, changes of ownership and dispute resolution. |
| code_of_conduct | Gap | Adopt and publish a conduct policy with a reporting channel. |
| roles_responsibilities | Partial | CODEOWNERS routes reviews. Assign release, security and triage responsibilities. |
| access_continuity | Review | Confirm a recovery plan covering repository access, publishing and DNS privately. |
| bus_factor | Review | Demonstrate a second person able to maintain and publish independently. |
| documentation_roadmap | Gap | [Open items](06-open-items-and-roadmap.md) provide a starting point. Define a dated year of plans and exclusions. |
| documentation_architecture | Evidence | [Architecture and data flow](THREAT_MODEL.md). |
| documentation_security | Evidence | [Threats and residual risks](THREAT_MODEL.md) and [hardware limits](../SECURITY.md). |
| documentation_quick_start | Evidence | [README](../README.md) includes installation and initial commands. |
| documentation_current | Evidence | Compare README, site and changelog at each release. See v0.1.7 updates. |
| documentation_achievements | Partial | Passing linked on README and site. Verify recognition-to-publication times. |
| accessibility_best_practices | Review | Review keyboard navigation, contrast, screen reader output and CLI errors. |
| internationalization | Gap | CLI strings lack a translation layer. Assess actual audience needs. |
| sites_password_security | Possible N/A | GitHub manages authentication. The static site stores no user passwords. |
| maintenance_or_update | Partial | Release notes document changes. Specify supported versions and upgrade steps. |
| report_tracker | Evidence | GitHub Issues and [reporting instructions](../CONTRIBUTING.md). |
| vulnerability_report_credit | Review | Check the last year of resolved reports and anonymity requests privately. |
| vulnerability_response_process | Evidence | [Private intake](../SECURITY.md) and [incident response](THREAT_MODEL.md#incident-response). |
| coding_standards | Gap | Choose conventions for Python and 8051 assembly. |
| coding_standards_enforced | Gap | Automate applicable conventions. Workflow lint alone covers neither language. |
| build_standard_variables | Possible N/A | Python packaging builds no native extension. SDCC is a test dependency. |
| build_preserve_debug | Possible N/A | No native distribution step strips debugging information. |
| build_non_recursive | Evidence | Single setuptools project without recursive subdirectory builds. |
| build_repeatable | Partial | Synthetic patch comparisons exist. Compare independent wheel and sdist rebuilds byte for byte. |
| installation_common | Evidence | Standard pip install and uninstall using the package name in pyproject.toml. |
| installation_standard_variables | Evidence | pip supports virtual environments and target directories. |
| installation_development_quick | Evidence | [Developer setup](../CONTRIBUTING.md) covers test locks and optional tooling. |
| external_dependencies | Evidence | [Package metadata](../pyproject.toml), hashed locks and versioned workflow inputs. |
| dependency_monitoring | Partial | Dependabot, dependency review and weekly Python audits. Track standalone tools and remediation times. |
| updateable_reused_components | Evidence | Locks and workflow references can be updated independently of shipped code. |
| interfaces_current | Review | Review deprecated APIs across supported Python and native interfaces. |
| automated_integration_testing | Evidence | [CI](../.github/workflows/ci.yml) runs the test matrix on main and pull requests. |
| regression_tests_added50 | Review | Map six months of fixes to regression tests and compute the proportion. |
| test_statement_coverage80 | Evidence | CI enforces 90% statements across src. Record the assembly measurement boundary. |
| test_policy_mandated | Evidence | [Contribution policy](../CONTRIBUTING.md) requires tests for substantial features. |
| tests_documented_added | Evidence | The same policy appears in the change submission instructions. |
| warnings_strict | Partial | Syntax warnings fail compilation. Review broader warning classes and exceptions. |
| implement_secure_design | Evidence | [Threat model](THREAT_MODEL.md) describes explicit controls and fail-closed behavior. |
| crypto_weaknesses | Evidence | SHA-256 pins and signed provenance. Device CRC is only a corruption check. |
| crypto_algorithm_agility | Review | Assess agility of fixed digests and external signing infrastructure. |
| crypto_credential_agility | Possible N/A | The CLI stores no credentials or private signing keys. |
| crypto_used_network | Possible N/A | The shipped CLI has no network protocol. CI uses HTTPS. |
| crypto_tls12 | Possible N/A | No TLS client or server in the shipped product. |
| crypto_certificate_verification | Possible N/A | The local CLI performs no TLS handshakes. |
| crypto_verification_private | Possible N/A | No authenticated HTTP headers sent by the product. |
| signed_releases | Evidence | [Verification guide](../SECURITY.md#verifying-releases-from-v016) for signed release subjects since v0.1.6. |
| version_tags_signed | Gap | Recent Git tags lack tag signatures. Artifact attestations cover separate objects. |
| input_validation | Partial | Tests cover image and transport validation. Inventory every external input and exception. |
| hardening | Partial | Document hardening options for native boundaries and device code. |
| assurance_case | Partial | Map each security requirement to threats, mitigations, negative tests and remaining risk. |
| static_analysis_common_vulnerabilities | Evidence | CodeQL extended scans Python and Actions. Assembly is outside that scope. |
| dynamic_analysis_unsafe | Partial | [Fuzzing](../fuzz/README.md) and simulation do not establish overwrite detection for assembly or ctypes. Review scope and add detector evidence. |
