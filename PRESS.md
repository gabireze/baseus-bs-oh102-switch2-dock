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

#### International press & syndication

| Date | Outlet | Language(s) | Link |
| --- | --- | --- | --- |
| 2026-12-31 | Yahoo Tech | EN | [Software engineer cracks Nintendo Switch 2 dock check (Tom's Hardware syndication)](https://tech.yahoo.com/ai/gemini/articles/software-engineer-cracks-nintendo-switch-122000399.html) |
| 2026-12-31 | MSN | EN, ZH | [US](https://www.msn.com/en-us/technology/hardware-and-devices/software-engineer-cracks-nintendo-switch-2-dock-check-with-gpt-6-3-astra-and-gemini-neon/ar-AA2kGSm3) · [UK](https://www.msn.com/en-gb/technology/hardware-and-devices/software-engineer-cracks-nintendo-switch-2-dock-check-with-gpt-6-3-astra-and-gemini-neon/ar-AA2kGjJR) · [China](https://www.msn.com/zh-cn/%E7%A7%91%E6%8A%80/%E7%A1%AC%E4%BB%B6%E5%92%8C%E8%AE%BE%E5%A4%87/ai%E8%81%94%E6%89%8B%E7%A0%B4%E8%A7%A3ns2%E5%BA%95%E5%BA%A7%E9%99%90%E5%88%B6-%E6%99%AE%E9%80%9Ausbc%E6%89%A9%E5%B1%95%E5%9D%9E%E8%BE%93%E5%87%BA4k60%E5%B8%A7/ar-AA2kGjPb) |
| 2026-12-31 | GamerSky (游民星空) | ZH | [Switch 2 dock check bypassed on a stock Baseus USB-C hub for 4K60 output](https://www.gamersky.com/news/202612/2284001.shtml) |
| 2027-01-01 | 17173 | ZH | [Baseus USB-C hub modified into 4K60 Switch 2 dock](https://news.17173.com/content/01012027/020117469.shtml) |
| 2026-12-31 | iXBT.com | RU | [GPT-6.3 Astra and Gemini helped bypass Nintendo's dock check on a Baseus USB hub for 4K 60fps Switch 2 output](https://www.ixbt.com/news/2026/12/31/gpt-63-astra-i-gemini-pomogli-oboiti-zashhitu-nintendo-usb-xab-baseus-prevratilsia-v-polnocennuiu-v-dok-stanciiu-dlia-nintendo-switch-2-s-vyvodom-video-4k-60-ks.html) |
| 2026-12-31 | Mezha (Межа) | 12 languages | [EN](https://mezha.net/eng/news/mezha-ba0c2233740ea592ec47e2fc_engineer_uses_gpt-6-3/) · [UK](https://mezha.net/ua/news/mezha-ba0c2233740ea592ec47e2fc_inzhener_vikoristovuie_gpt-6-3/) · [JA](https://mezha.net/jp/news/mezha-ba0c2233740ea592ec47e2fc_engineer-uses-gpt-6-3-astra/) · [ZH](https://mezha.net/ch/news/mezha-ba0c2233740ea592ec47e2fc_engineer-uses-gpt-6-3-astra/) |
| 2026-12-31 | DiarioBitcoin | ES | [Ingeniero brasileno convierte un hub Baseus en dock de Switch 2 con ayuda de IA](https://www.diariobitcoin.com/software/ingeniero-brasileno-convierte-un-hub-baseus-en-dock-de-switch-2-con-ayuda-de-ia/) |
| 2027-01-01 | Thisisgame Thailand | TH | [Engineer mods Baseus USB-C hub into a Nintendo Switch 2 dock](https://thisisgamethailand.com/games/console-pc/switch/engineer-mod-baseus-nintendo-switch-2-dock) |
| 2026-12-31 | TheLab.gr | EL | [Baseus USB-C hub works as a Switch 2 dock with a 1,907-byte patch](https://www.thelab.gr/news/gaming/%CE%AD%CE%BD%CE%B1-usb-c-hub-%CF%84%CE%B7%CF%82-baseus-%CE%BB%CE%B5%CE%B9%CF%84%CE%BF%CF%85%CF%81%CE%B3%CE%B5%CE%AF-%CF%89%CF%82-dock-%CE%B3%CE%B9%CE%B1-%CF%84%CE%BF-switch-2-%CE%BC%CE%B5-patch-1907-bytes-r12977/) |
| 2026-12-31 | Logic-Sunrise | FR | [Switch 2: un hub USB-C Baseus transforme en station d'accueil 4K 60 Hz](https://www.logic-sunrise.com/forums/topic/110028-switch-2-un-hub-usb-c-baseus-transforme-en-station-d%E2%80%99accueil-4k-60-hz-grace-a-l%E2%80%99ia/) |
| 2026-12-31 | Innovative Production / IP News | JA, EN | [JA](https://innovative-production.jp/news/switch-2-dock-1907-byte-ai-patch-vl103-deep-dive) · [EN](https://innovative-production.jp/en/news/switch-2-dock-1907-byte-ai-patch-vl103-deep-dive) |
| 2027-01-01 | TopicBase | JA | [Technical analysis of the Baseus USB-C hub Nintendo Switch 2 patch](https://topicbase.app/articles/%E3%82%BD%E3%83%95%E3%83%88%E3%82%A6%E3%82%A7%E3%82%A2%E3%82%A8%E3%83%B3%E3%82%B8%E3%83%8B%E3%82%A2%E3%81%A8AI%E3%81%AB%E3%82%88%E3%82%8BBaseus%E8%A3%BDUSB-C%E3%83%8F%E3%83%96%E3%81%AENintendo-Switch-5dfb6b623906/) |
| 2026-12-31 | GeekFan (极客范) | ZH | [Reverse-engineering breakdown of the 1,907-byte Switch 2 dock patch](https://www.geekfan.net/news/1231472429.html) |
| 2026-12-31 | MLQ.ai | EN | [AI-assisted 1,907-byte patch turns a Baseus hub into a 4K60 Switch 2 dock](https://mlq.ai/news/ai-assisted-1907-byte-patch-turns-a-baseus-hub-into-a-4k60-switch-2-dock/) |
| 2026-12-31 | Migovi | VI, EN, ZH-TW | [VI](https://migovi.com/nintendo-switch-2-mo-khoa-dock-hub-baseus/) · [EN](https://migovi.com/en/nintendo-switch-2-mo-khoa-dock-hub-baseus/) · [ZH-TW](https://migovi.com/tw/nintendo-switch-2-mo-khoa-dock-hub-baseus/) |
| 2026-12-31 | Runet.news | RU | [Baseus USB-C hub Switch 2 4K60 HDR dock patch coverage](https://runet.news/news/97893) |

#### Brazilian press & community (PT-BR)

| Date | Outlet | Language(s) | Link |
| --- | --- | --- | --- |
| 2026-12-31 | TudoCelular | PT-BR | [Nintendo Switch 2: engenheiro brasileiro cria dock alternativa com hub Baseus e ajuda de IA](https://www.tudocelular.com/curiosidade/noticias/n270699/nintendo-switch-2-dock-alternativa-chatgpt.html) |
| 2026-12-31 | Universo Nintendo | PT-BR, EN | [PT](https://universonintendo.com/brasileiro-transforma-hub-usb-c-em-dock-do-switch-2-com-auxilio-de-ia/) · [EN](https://universonintendo.com/brasileiro-transforma-hub-usb-c-em-dock-do-switch-2-com-auxilio-de-ia/?lang=en) |
| 2026-12-31 | MobileBit | PT-BR | [Nintendo Switch 2: base alternativa com hub USB-C Baseus](https://www.mobilebit.com.br/games/2026/12/31/nintendo-switch-2-base-alternativa/) |
| 2026-12-31 | AntiHype | PT-BR | [Switch 2 dock: adaptador USB-C 4K 60Hz com patch de IA](https://antihype.com.br/c/hardware/switch-2-dock-adaptador-usb-c-4k-60-ia-patch/) |
| 2026-12-31 | TabNews (author write-up) | PT-BR | [Engenharia reversa em um hub USB-C Baseus para rodar 4K60 HDR10 no Nintendo Switch 2](https://www.tabnews.com.br/gabireze/engenharia-reversa-em-um-hub-usb-c-baseus-para-rodar-4k60-hdr10-no-nintendo-switch-2-patch-de-1-907-bytes-em-8051) |

#### Podcast

- **Tech News Today | The Daily News Now!** (EN) — *Microbes on Mars • AI-Modded Switch 2 Dock • 1990s Tech Legacy*: [Apple Podcasts](https://podcasts.apple.com/us/podcast/podcast/id1831466851/episodes?l=pt) · [Amazon Music](https://music.amazon.co.jp/podcasts/66fdf6b9-ca46-4582-9988-baf75746d11b/episodes/962f82d5-1720-4837-80cf-9a82ce9eab07/tech-news-today-2-min-news-the-daily-news-now-microbes-on-mars-%E2%80%A2-ai-modded-switch-2-dock-%E2%80%A2-1990s-tech-legacy-tech-news-news)
