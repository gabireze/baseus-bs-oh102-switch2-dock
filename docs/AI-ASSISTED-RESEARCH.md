# AI-assisted research · Switch 2 Dock

Gabriel de Rezende Gonçalves led this project, selected the experiments, made the engineering decisions and performed the physical tests. With a software engineering background and no electronics bench, he approached his first reverse-engineering project through software. [mkopec’s research](https://github.com/mkopec/switch2-hub-patcher) supplied the starting point for the Switch 2 investigation.

## How the work was split

- Gabriel used OpenAI Codex (GPT-6.3 Astra) and Google Antigravity (Gemini Neon) to trace 8051 instructions, propose explanations, develop Python tools and assembly patches, write tests, review code and prepare documentation. These tool and model names come from the author.
- One agent would propose an interpretation or change. The other could examine the underlying bytes and challenge its assumptions. Agreement between agents provided a hypothesis to test, never an independent hardware result.
- [REA](https://github.com/morluto/rea) 6.9.0 helped check hashes and inspect byte distributions and entropy. Separate Python analysis traced code references. A long erased region alone cannot establish that it is safe to use.
- The investigation cross-checked manufacturer material, unofficial technical references, public firmware packages, open-source tools and observations from the author's own unit.

## How a hypothesis failed

A probe intended to distinguish the console from laptops looked promising in software. On the tested unit, V7-Dual charged the console but produced no TV signal with either charger. Removing that probe and changing the initial power role improved attachment. Reconnection still exposed a second problem. Firmware analysis showed that the controller could discard a display notification during a roughly 300 ms interval after DisplayPort configuration.

[Review the seven iterations](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/01-physical-validation-campaign.md) and [the firmware analysis](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/02-root-causes-and-architecture.md).

## What the evidence establishes

| Evidence | Scope | Limit |
| --- | --- | --- |
| Static analysis | Firmware branches, descriptors and timing conditions | Cannot establish electrical behavior |
| Simulation | Selected CPU paths and error handling with synthetic inputs | Cannot establish physical recovery |
| Physical observation | Video, power and peripheral behavior on one hub | Cannot predict another revision |
| Independent reproduction | Open request for another owner's results | No second unit confirmed here |

The project recovered the complete 512 KiB image from the reference unit. The Dock tools rebuild a modified 32 KiB controller image from a verified original. These operations do not recover the manufacturer's source code. The repositories exclude proprietary images. There was no dedicated USB-PD analyzer capture, so negotiation diagrams describe inferred behavior.

[Report a revision or result](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues/new/choose) · [Compatibility record](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/COMPATIBILITY.md)
