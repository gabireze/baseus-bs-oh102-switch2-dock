# 07 — Master References, Datasheets, Community Repos & Credits

> **Authorship Note:** All Baseus BS-OH102 hardware/SPI characterization (`Puya P25Q40H`, `VL822 06D4`, `VL103 138.81.2.38`), discovery of the `300 ms` HPD-enable gate (`XDATA[0x0070].7` at `0x1451–0x1457` / `0x19A7` / `0x3453`), `dp_status_hook` (`0x0F46`), `sw2_wake_hpd_pump` (`0x7630`), native Baseus HPD bit mapping (`0x1B`, `0x21`, `0x25`, `0x3A`), DPCD & 4K@60Hz HDR10 validation of the stock Realtek `"Dp1.4"` (FW `2.0`) bridge, the guarded dual-bank WinUSB SPI flasher, the zero-dependency 8051 assembler/simulator, and the 7-iteration physical Switch 2 (`23.6.0`) campaign were led by **Gabriel de Rezende Gonçalves** with [AI assistance](AI-ASSISTED-RESEARCH.md).

---

## 1. Companion Hub Research Repository

- **Baseus BS-OH102 Hub-Only Hardware & VL103 Research:** <https://github.com/gabireze/baseus-bs-oh102-research> — standalone hardware teardown, shared SPI layout, DP 1.4 / HDR10 telemetry, and non-console USB-C PD / DP Alt Mode 8051 analysis.

---

## 2. Nintendo Switch 2 Dock Community Repositories & Technical Write-Ups

- **Michał Kopeć (`mkopec/switch2-hub-patcher`, commit `0c6e5e6`):**
  - Repository: <https://github.com/mkopec/switch2-hub-patcher>
  - Technical blog post: <https://blog.nozomi.space/posts/sw2_dock/>
  - Foundational 6-stage Switch 2 VDM protocol work on Cable Matters `201031-BLK` (`VL103 10.48.3.22` + `RTD2142`).
- **`theofficialgman/switch2-hub-patcher` — PR #2 (`switch-dock`, commit `0017e32`):**
  - Pull Request: <https://github.com/mkopec/switch2-hub-patcher/pull/2>
  - Tree: <https://github.com/theofficialgman/switch2-hub-patcher/tree/0017e3266ea1d8b56256e3eb5471927dd6a8a7ee>
  - Key conceptual references adapted to Baseus `138.81.2.38`: Source-first DRP attach policy (`switch1_power.asm`), Sleep/Wake HPD observations (`switch2_sleep.asm`), `15 V / 2.60 A` power floor & Sink identity guard (`power_identity.asm`), and `partner_identity.asm`.
- **`sap6/s2dock` (`docs/internals.md`):**
  - Repository: <https://github.com/sap6/s2dock> · Internals: <https://github.com/sap6/s2dock/blob/main/docs/internals.md>
  - Direct official Switch 2 dock measurements confirming `DP Status Update = 0x1A` (HPD Low) → `DP Configure ACK` → `DP Attention 0x9A` (HPD High) after ~101 ms, and `0x23(1)` / `0x23(0)` semantics.
- **`doublegate/switch2-hub-patcher` (`99c6faf`):**
  - Repository: <https://github.com/doublegate/switch2-hub-patcher> — `research/DP_HDR_AND_VRR.md` (explaining washed-out HDR on `RTD2142` when Switch 2 omits BT.2020 DP signaling, plus `RTD2172` register notes).
- **`8796n/nyan-real-firmware-kit`:**
  - Repository: <https://github.com/8796n/nyan-real-firmware-kit> — documenting the Switch 2 OS 23.0 `cmd 0x02` transition (`0003005F → 0003006E`) and VRR limits on third-party docks.
- **`jdmarinv/JYS-NS2289`:**
  - Repository: <https://github.com/jdmarinv/JYS-NS2289> — historical reference for portable third-party dock sleep/wake behavior.

---

## 3. Public USB-PD Captures (LTT Labs CY4500)

- **LTT Labs Technical Article (Aug 30, 2025):** <https://www.lttlabs.com/articles/2025/08/30/nintendo-switch-2-dock-usb-c-compatibility>
- **Public CY4500 `Messages.csv` Captures:** <https://drive.google.com/drive/folders/18mJ-fs6cqFQpWfkbmIJkh4snPRRngpuJ>

---

## 4. Silicon Datasheets & USB-IF Specifications (External Public URLs)

- **VIA Labs `VL103` Product Page & Datasheet:** <https://www.via-labs.com/product_show.php?id=99> · <https://datasheet.lcsc.com/lcsc/2410121546_VIA-Labs-VL103-Q4_C209758.pdf>
- **VIA Labs `VL822` Product Page & Datasheet:** <https://www.via-labs.com/product_show.php?id=92> · <https://datasheet4u.com/pdf/1544467/VL822-Q8.pdf>
- **Puya `P25Q40H` SPI NOR Flash Datasheet (V2.0):** <https://www.puyasemi.com/download_path/%E6%95%B0%E6%8D%AE%E6%89%8B%E5%86%8C/Flash/P25Q40H_20H_10H_05H_Datasheet_V2.0.pdf>
- **USB Power Delivery R3.2 & PD3 CTS r1.4:** <https://www.usb.org/documents> · <https://www.usb.org/sites/default/files/USB%20PD3%20CTS%20r1.4%20V5_OR.pdf>
- **Baseus StarJoy / JoyStar 8-in-1 Product & Public Teardown References:** <https://www.baseus.com/products/joystar-8-in-1-usb-c-hub> · <https://www.chongdiantou.com/archives/187907.html> · <https://oshwhub.com/barryblueice/usb-multi-protocol-three-disk-bo>

---

## 5. `fwupd` (VLI Plugin), Shared SPI Dual-Bank, Comparative Public Firmwares & OS APIs

- **`fwupd` Issue #2940 (VIA Labs `SherlockChu219` — official `VL103` dual-bank `FW1 0x20000` / `FW2 0x28000` failover spec):** <https://github.com/fwupd/fwupd/issues/2940>
- **`fwupd` Issue #2523 (`VL817`/`VL822` + `VL103` Shared SPI Update):** <https://github.com/fwupd/fwupd/issues/2523>
- **`fwupd` Issue #2806 (VIA Labs / VLI devices):** <https://github.com/fwupd/fwupd/issues/2806>
- **`fwupd` VLI Plugin Source & LVFS Catalog:** <https://github.com/fwupd/fwupd/tree/main/plugins/vli> · <https://fwupd.org/>
- **Public Comparative VIA Labs Firmware References (static study only, never flashed to Baseus):**
  - `VL822` comparative surface (`asus-pg42uq-firmware-re`): <https://github.com/schlarpc/asus-pg42uq-firmware-re/blob/main/usb_surface.md>
  - `VL822Q7` `0984`/`09C4` comparative firmware reference (Station-Drivers): <https://www.station-drivers.com/index.php/component/remository/Drivers/Via/USB/Firmwares/Via-VL822/Via-VL822Q7-USB-3_2-Controller-Firmware-Version-09C4-0984-6819/>
  - LVFS `VL103`/`VL103R` comparative packages analyzed statically (Lenovo Travel Hub, Lenovo Mini Dock, Fujitsu P2711 Hub) via <https://fwupd.org/>
- **Linux Kernel USB-PD & Hub Headers:** <https://github.com/torvalds/linux/blob/master/include/linux/usb/pd.h> · <https://github.com/torvalds/linux/blob/master/include/linux/usb/pd_vdo.h> · <https://github.com/torvalds/linux/blob/master/include/uapi/linux/usb/ch11.h>
- **Microsoft Learn — WinUSB Control Transfers & WDM:** <https://learn.microsoft.com/en-us/windows/win32/api/winusb/nf-winusb-winusb_controltransfer> · <https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/usb/ns-usb-_urb_control_transfer>
- **Ubuntu 26.04.1 LTS (Live USB environment used for passive DPCD / EDID / ELD measurements):** <https://releases.ubuntu.com/> · <https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/>
