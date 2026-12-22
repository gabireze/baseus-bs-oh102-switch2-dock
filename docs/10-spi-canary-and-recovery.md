# 10 — Shared SPI WinUSB Protocol, Canary `0x07F000` Proof & Hardware Recovery

This document provides the low-level SPI transport details, the non-destructive canary write proof, and the hardware recovery procedure if anything ever goes wrong.

---

## 1. VIA Labs Billboard (`2109:8818`) WinUSB Control Protocol

The Baseus BS-OH102's `VL822` (`REV_06D4`) exposes an internal USB Billboard interface (`USB\VID_2109&PID_8818`, interface descriptor `09 04 00 00 00 11`, inbox `WINUSB` service on Windows) that proxies SPI NOR commands directly to the shared **Puya `P25Q40H`** (`512 KiB`, 3.3 V):

| SPI Command | Direction | 8-Byte USB Setup Packet (Hex) | Data Length | Notes |
|---|---|---|---|---|
| `RDID (0x9F)` | IN (`0xC0`) | `c0 c1 9f 00 00 00 04 00` | 4 B | Returns `85 60 13 85` (`Puya P25Q40H`) |
| `RDSR (0x05)` | IN (`0xC0`) | `c0 c1 05 00 00 00 01 00` | 1 B | `bit 0 = WIP`, `bit 1 = WEL`, `BP0..BP4` |
| `RDSR2 (0x35)` | IN (`0xC0`) | `c0 c1 35 00 00 00 01 00` | 1 B | `SRP1`, `QE`, `CMP` |
| `READ (0x03)` | IN (`0xC0`) | `c0 c4 03 <addr24_be> 40 00` | 64 B | 24-bit big-endian address, 64-byte aligned |
| `WREN (0x06)` | OUT (`0x40`) | `40 c1 06 00 00 00 00 00` | 0 B | Verified immediately via `RDSR` (`(SR1 & 3) == 2`) |
| `SE 4 KiB (0x20)` | OUT (`0x40`) | `40 c4 20 <addr24_be> 00 00` | 0 B | Hard-locked in `sw2-oh102` to `[0x20000, 0x30000)` |
| `PP 64 B (0x02)` | OUT (`0x40`) | `40 d4 02 <addr24_be> 40 00` | 64 B | Hard-locked in `sw2-oh102` to `[0x20000, 0x30000)` |

---

## 2. Non-Destructive Canary Proof (`0x07F000`) **[Physical Evidence]**

Before ever erasing a firmware bank, the write/erase protocol was tested on the author's hub inside the empty 4 KiB tail sector **`0x07F000–0x07FFFF`**:

| Step | Physical Measurement |
|---|---|
| Preflight (`JEDEC` / `SR1` / `SR2` / boundary reads) | `30.78 ms` · `JEDEC = 85 60 13 85`, `SR1 = 0x00`, `SR2 = 0x00` |
| `WREN (0x06)` → `RDSR (0x05)` | `0.29 ms` · `SR1 = 0x02` (`WEL = 1`) |
| `Page Program 64 B (0x02)` at `0x07F000` | `2.62 ms` (2 `WIP` polls) · `64/64` bytes verified, adjacent `0x07F040` still `100% 0xFF` |
| `Sector Erase 4 KiB (0x20)` at `0x07F000` | `18.89 ms` (9 `WIP` polls) · `4,096/4,096` bytes restored to `0xFF` |
| Full `512 KiB` post-canary readback | `3,277.7 ms` · `SHA-256` 100% identical to factory backup |

Across the subsequent **7 full physical `V6`–`V7` flashes**, mirroring `FW2` took `~2.37 s`, flashing `FW1` took `~2.52–2.84 s`, and the full `512 KiB` post-flash readback audit took `~2.88–3.27 s` — **56/56 `4 KiB` sectors verified on attempt #1**.

---

## 3. Dual-Bank `FW2` Contingency, Flash Guards & Failure Limits

Before erasing or programming any sector, `sw2-oh102 flash` protects input files (`--backup` and `--image`, including equivalent paths and symlinks) from accidental overwrite by `--log`, deterministically rebuilds `V7-SF-HPD2` from the verified stock `138.81.2.38` slice, and requires the target image bytes to match the exact approved `SHA-256` (`e63a4109...`). Arbitrary CRC-valid binaries are rejected across both the CLI and public Python API. Atomic JSON checkpoints (`temp file` + `flush` + `os.fsync` + `os.replace`) are **mandatory** before each independent destructive stage transition (`stage2_fw2_stock_mirror`, `stage3_fw1_flash`, and optional `stage3b_fw2_clear`), so a log-storage failure between banks aborts safely without mutating the next bank, while emergency rollback remains non-blocking on storage errors (`OSError`). After any interrupted or failed `os.replace()`, `_reconcile_persisted_checkpoint()` inspects the local destination JSON so `checkpoint_sequence` remains strictly monotonic within the same `operation_id` (never reusing a sequence already promoted to disk, and preferring a documented gap over reuse when disk state is ambiguous). Ordinary storage errors are separated from voluntary `KeyboardInterrupt` (`Ctrl+C`) during intermediate checkpoints (`status: "interrupted"`, CLI exit code `130`). If the first `Ctrl+C` interrupts final persistence after Stage 4 completes, `sw2-oh102` performs at most **one** bounded telemetry-only retry (zero SPI ops) preserving `hardware_operation_completed: true`, `final_audit_status: "passed"`, `telemetry_interrupted: true`, and the verified `final_known_state` while still propagating `KeyboardInterrupt`. Verified offline across 96 simulated fault-injection scenarios (`before_io`, `before_kbd`, `after_kbd` across `flash`, `restore`, `rollback`, `rollback_ok`); atomic replacement reduces torn-JSON risk during host software interruptions, though not unconditionally against host power loss or physical storage failure.

| Failure Scenario | Protected by `FW2` Stock Mirror? | Recovery Method & Limits |
|---|---|---|
| Power loss or USB unplug **mid-erase / mid-write of `FW1`** | **Mitigated** (`VL103` boot ROM detects invalid `FW1` `CRC-16/USB` and boots stock from `FW2 0x28000`, per `fwupd#2940`, assuming flash outside `FW1` and power rails remain intact) | Reconnect solo to Windows and run `sw2-oh102 restore` if `2109:8818` enumerates |
| Sector write error caught by `sw2-oh102 flash` | **Mitigated** (`sw2-oh102 flash` attempts automatic `FW1` rollback to stock and persists both original and any rollback error in `--log`) | Wait for auto-rollback to finish before unplugging; inspect `--log` if rollback fails |
| Flashing a **CRC-valid firmware that deadlocks `VL103` after boot** or loss of `2109:8818` | **NO** (`VL103` boot ROM loads `FW1` because CRC is valid) | External **3.3 V SPI programmer** (`CH341A` verified for 3.3 V logic + SOIC-8 clip), still subject to PCB and flash electrical integrity |
| Accidentally overwriting `VL822` (`0x00000–0x1FFFF`) | **Blocked by hard address lock in `sw2-oh102`** | Never bypass `[0x20000, 0x30000)` bounds; if ever corrupted externally, reflash full `512 KiB` backup via 3.3 V SPI clip |

---

## 4. Emergency External Recovery (`CH341A` 3.3 V + SOIC-8 Clip)

If a hub ever stops enumerating `2109:8818` after a bad custom experiment, an external 3.3 V SPI programmer provides a USB-independent recovery path (though not an unconditional guarantee, as recovery still depends on the electrical integrity of the PCB, power rails, and `Puya P25Q40H` flash IC):

1. **Verify your programmer outputs 3.3 V logic** on `VCC`, `CS`, `CLK`, `DI`, `DO` (many stock black `CH341A` boards output 5 V on signal pins unless modified — **5 V can permanently damage the 3.3 V `Puya P25Q40H`, `VL822`, and `VL103`!**).
2. Unplug the hub completely from all USB/HDMI/PD cables, open the enclosure, locate the 8-pin SOIC-8 `Puya P25Q40H` chip, and attach the SOIC-8 test clip (pin 1 aligned).
3. Flash your original **`512 KiB` factory backup** back with `flashrom`:
   ```bash
   flashrom -p ch341a_spi -r current_broken_512k.bin
   flashrom -p ch341a_spi -w backups/bs-oh102-stock-512k.bin
   flashrom -p ch341a_spi -v backups/bs-oh102-stock-512k.bin
   ```
4. Remove the clip and test the hub solo on a PC to verify factory enumeration and flash contents.
