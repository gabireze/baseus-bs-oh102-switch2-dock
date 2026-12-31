# Switch 2 Dock · Press kit

This project documents how one Baseus StarJoy 8-in-1 (BS-OH102) delivered a 4K60 HDR10 signal from a Nintendo Switch 2 after a change to its USB Power Delivery firmware. This repository contains the Switch 2 patch and testing guide. Gabriel de Rezende Gonçalves recovered a complete 512 KiB flash image from his hub and analyzed its controller firmware in software. Seven physical iterations exposed a timing problem. The controller could discard an early display notification even when charging worked. The final patch waits for the controller to be ready. The Realtek video bridge runs its original firmware.

## What was tested?

- **One hub, one researcher.** Both projects describe the same unit. Independent reproduction remains open. [See the revision and limits](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/COMPATIBILITY.md).
- **Switch 2 system 23.6.0.** The test setup delivered 3840 × 2160 at 60 Hz with HDR10, HDMI audio, a USB keyboard, wired networking and charging together. Color was judged visually. A wired connection alone does not establish gigabit throughput.
- **Windows 11 and Apple Silicon macOS.** Laptop tests covered video, data and power. HDMI audio on macOS remains unresolved. See the [host measurements](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/11-host-compatibility-and-benchmarks.md).

## Questions for publication

**Does every BS-OH102 work?** That remains unknown. Matching product names can hide different components. Docking an already sleeping console also needed another lock and unlock on the reference unit.

**Is the firmware available?** The public projects distribute source and tools. The manufacturer image stays private. Rebuilding a patch requires a compatible original backup. Flashing can permanently disable a hub.

**How was AI used?** AI assisted firmware analysis, coding and testing. Gabriel directed the investigation and ran the physical trials. [Read the methodology](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/AI-ASSISTED-RESEARCH.md).

## Author and resources

Gabriel de Rezende Gonçalves is a Brazilian software engineer with a degree in Software Engineering and an MBA in Solutions Architecture. This was his first reverse-engineering project. [mkopec’s original work](https://github.com/mkopec/switch2-hub-patcher) inspired the investigation. This independent project has no manufacturer endorsement.

- [Author and public contact options](https://github.com/gabireze) · [Public questions](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues/new/choose)
- [Seven physical trials and their results](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/blob/main/docs/01-physical-validation-campaign.md) · [Architecture and timing diagrams](https://gabireze.com.br/baseus-bs-oh102-switch2-dock/press/#figures)
- [Dock implementation](https://github.com/gabireze/baseus-bs-oh102-switch2-dock) · [Hardware research](https://github.com/gabireze/baseus-bs-oh102-research)

The figures are explanatory illustrations. No photographs or demonstration footage are included. Please arrange permission and credit with the author before using separate media.

## Press coverage

### Featured

- **Tom's Hardware** (2026-12-31, EN): [Software engineer cracks Nintendo Switch 2 dock check with GPT-6.3 Astra and Gemini Neon: 1,907-byte patch turns Baseus USB-C hub into a 4K 60Hz HDR dock](https://www.tomshardware.com/video-games/nintendo/software-engineer-cracks-nintendo-switch-2-dock-check-with-gpt-6-3-astra-and-gemini-neon-1-907-byte-patch-turns-baseus-usb-c-hub-into-a-4k-60hz-hdr-dock)

### Additional coverage and community write-ups

| Date | Outlet | Language | Link |
| --- | --- | --- | --- |
| 2026-12-31 | TudoCelular | PT-BR | [Nintendo Switch 2: engenheiro brasileiro cria dock alternativa com hub Baseus e ajuda de IA](https://www.tudocelular.com/curiosidade/noticias/n270699/nintendo-switch-2-dock-alternativa-chatgpt.html) |
| 2026-12-31 | iXBT.com | RU | [GPT-6.3 Astra and Gemini helped bypass Nintendo's dock check on a Baseus USB hub for 4K 60fps Switch 2 output](https://www.ixbt.com/news/2026/12/31/gpt-63-astra-i-gemini-pomogli-oboiti-zashhitu-nintendo-usb-xab-baseus-prevratilsia-v-polnocennuiu-v-dok-stanciiu-dlia-nintendo-switch-2-s-vyvodom-video-4k-60-ks.html) |
| 2026-12-31 | DiarioBitcoin | ES | [Ingeniero brasileno convierte un hub Baseus en dock de Switch 2 con ayuda de IA](https://www.diariobitcoin.com/software/ingeniero-brasileno-convierte-un-hub-baseus-en-dock-de-switch-2-con-ayuda-de-ia/) |
| 2026-12-31 | MLQ.ai | EN | [AI-assisted 1,907-byte patch turns a Baseus hub into a 4K60 Switch 2 dock](https://mlq.ai/news/ai-assisted-1907-byte-patch-turns-a-baseus-hub-into-a-4k60-switch-2-dock/) |
| 2026-12-31 | Migovi | VI | [Nintendo Switch 2: Mo khoa dock tu hub Baseus](https://migovi.com/nintendo-switch-2-mo-khoa-dock-hub-baseus/) |
| 2026-12-31 | Runet.news | RU | [Baseus USB-C hub Switch 2 4K60 HDR dock patch coverage](https://runet.news/news/97893) |
| 2026-12-31 | TabNews (author write-up) | PT-BR | [Engenharia reversa em um hub USB-C Baseus para rodar 4K60 HDR10 no Nintendo Switch 2](https://www.tabnews.com.br/gabireze/engenharia-reversa-em-um-hub-usb-c-baseus-para-rodar-4k60-hdr10-no-nintendo-switch-2-patch-de-1-907-bytes-em-8051) |
