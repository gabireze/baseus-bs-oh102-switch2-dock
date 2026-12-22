# Contributing

Community test reports, hardware revision logs, Scenario 4 investigations, and ports to other `VIA Labs VL103` hubs are very welcome!

## Ground Rules

1. **Never commit or attach proprietary binaries** (`.bin`, `.rom`, `.cab`, vendor `.pdf` datasheets, or full stock ROM disassemblies).
2. **Never post personal identifiers** (USB serial numbers, Ethernet MAC addresses, or host-identifying dumps).
3. **Classify every technical claim honestly:**
   - **Physical Evidence** (measured directly on hardware / Switch 2 / TV / Windows / Linux),
   - **Static Analysis** (derived from inspecting ROM offsets/instructions),
   - **Simulation** (verified inside `Sim8051`), or
   - **Hypothesis** (unmeasured explanation pending USB-PD analyzer capture).
4. **Keep the test suite 100% offline and zero-dependency:** `pytest` must pass using synthetic in-memory ROMs with no vendor binaries or connected hardware.

## Helpful Reports You Can Open Right Now

- Confirming `V7-SF-HPD2` on **another Baseus BS-OH102 unit** (share `sw2-oh102 inspect` metadata only, Switch 2 OS version, TV/monitor model, and charger model).
- Testing **Windows 11 / macOS / Linux laptops with an external PD charger** plugged into PD-IN on `V7-SF-HPD2`.
- Measuring Ethernet throughput and USB keyboard recovery after sleep and over an hour in Switch 2 TV mode with each charger.
- Sharing **USB-PD analyzer captures (e.g., CY4500 / KM003C / FNB58)** of Scenario 4 (plugging Switch 2 while already locked → unlocking).
- Reporting **different Baseus BS-OH102 PCB/firmware revisions** (`sw2-oh102 inspect` output only).
