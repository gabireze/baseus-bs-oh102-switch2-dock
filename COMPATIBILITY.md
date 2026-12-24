# Compatibility and independent reproduction

This repository contains the Switch 2 patch and testing guide. This register tracks Switch 2 docking with V7-SF-HPD2. Both repositories describe the **same single hub** with Puya P25Q40H flash and a Realtek Dp1.4 FW 2.0 bridge. No independent unit is confirmed in this register.

| Model | VL822 | VL103 | Evidence | Confirmed units |
| --- | --- | --- | --- | --- |
| BS-OH102 | 06D4 | 138.81.2.38 | Author tested | 1 |
| Other BS-OH102 revisions | Unknown | Unknown | Awaiting evidence | 0 |
| Other VL103 hubs | Unknown | Varies | Research only | 0 |

[Machine-readable register](compatibility.json) · [Physical evidence](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/01-physical-validation-campaign.md) · [Known limits](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/06-open-items-and-roadmap.md)

## Three ways to help

1. **Identify a revision.** Report the product model and any already known controller revisions. Unknown fields are welcome. No hardware modification or backup is needed.
2. **Compare offline.** If you already hold a private backup, use the offline inspect command described in the README. Transcribe only non-unique component models and versions. Keep files and full output private.
3. **Report an existing physical trial.** Include software versions, charger rating, connection order, display mode, successes out of attempts and failures. Distinguish waking while docked from attaching while asleep. Experimental writes can permanently disable a hub. Only experienced researchers with independent recovery equipment should consider them. Reporting never requires flashing.

[Choose a report form](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues/new/choose). Report each physical unit once across the two projects. Update the original issue with repeat attempts. Never upload firmware, raw logs, identifiers, screenshots or personal details. Use [private security reporting](SECURITY.md) for vulnerabilities.

## Review rules

Maintainers review the revision, test conditions and outcome before counting a distinct unit. Link the public report and update both registers together. Count repeat trials separately from units. Keep unsuccessful and inconclusive observations visible. A matching chip alone does not establish compatibility. [Porting research](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/05-porting-to-other-vl103-hubs.md) explains why.
