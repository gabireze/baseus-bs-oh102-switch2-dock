# VL103 `138.81.2.38` — `V7-SF-HPD2` 8051 Assembly

[`baseus_v7_sf_hpd2.asm`](baseus_v7_sf_hpd2.asm) is the exact MCS-51 (`8051`) code-cave overlay (`0x7000–0x7DE5`) physically validated on the **Baseus BS-OH102 (StarJoy 8-in-1)** with **Nintendo Switch 2 (`23.6.0`)** in `4K@60Hz HDR10`.

- **Stock Input (`138.81.2.38`):** `SHA-256 fedf2a43c9cf8b8dfbad6e773d9af59e6a5ff7417d53ce0b260d94f615e8fd56` · `CRC-16/USB 0x6111`
- **Patched Output (`V7-SF-HPD2`):** `SHA-256 e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d` · `CRC-16/USB 0x2076`

## Hook Table (11 Hooks)

| Offset | Stock Bytes | Replacement | Entry Label | Purpose |
|---|---|---|---|---|
| `0x5ABA` | `02 15 99` | `02 7A 10` | `boot_veneer` | Clear `IRAM 0x5C` & `XDATA 0x2BE0..0x2BE2` after boot |
| `0x5867` | `E4 90 2A 28` | `02 7A 00 00` | `reset_veneer` | Clear `IRAM 0x5C` & `XDATA 0x2BE0..0x2BE2` on PD reset |
| `0x1376` | `02 47 37` | `02 7A 20` | `ctrl_probe_hook` | Pass-through to stock `0x4737` (probe disabled in V7-SF-HPD2) |
| `0x13C3` | `90 2A 39 E0` | `02 77 00 00` | `pre_dr_swap_hook` | `sw2_wake_hpd_pump` (`300 ms` gate guard) + stock `DR_SWAP` |
| `0x5B3A` | `E5 2C 24 DE` | `02 70 00 00` | `source_router` | Nintendo `057E` VDM Stages 1/5/6 + `0x23(1)`/`0x23(0)`/`0x20` Sleep/Wake |
| `0x2FCC` | `12 28 87` | `12 7B 40` | `power_15v_hook` | 15.0 V `>= 2.60 A` 5.0 W hub power reserve (quotient call) |
| `0x2FD3` | `12 28 87` | `12 7B 40` | `power_15v_hook` | 15.0 V `>= 2.60 A` 5.0 W hub power reserve (remainder call) |
| `0x0C99` | `7F 05 12 55 3B` | `02 7C 40 00 00` | `identity_hook` | `Source+PD3` → `057E:2062` (6 VDOs); `Sink`/`PD2` → 100% stock |
| `0x0D19` | `7F 02 12 55 3B` | `02 7C A0 00 00` | `svid_hook` | `Source+PD3` → `057E + FF01`; `Sink`/`PD2` → 100% stock |
| `0x18FB` | `20 3A 1C` | `02 7D 60` | `s2_policy` | Source-preferred DRP (`0x44=0x05`, `0x45=0x06`) when PD-IN negotiated |
| `0x0F46` | `12 34 2B` | `12 7D C0` | `dp_status_hook` | `Source+PD3` → HPD Low (`0x1A`) in `DP Status Update`; `Sink`/`PD2` → stock |
