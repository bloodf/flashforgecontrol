# Notices

Flashforge Control is licensed under GPL-3.0-only. The Flashforge status fixture is derived from Spooler, copyright 2026 Dan J Moore, Heitor Ramon Ribeiro and Spooler contributors, GPL-3.0-only. The dashboard bundles Orca UI Foundation v6.1.1 and its dependencies; their license texts are included in the wheel.

The [workflow comparison](docs/device.md) credits the OrcaSlicer host, U1 Control, Kobra Control and community plugin authors. [Protocol sources](docs/compatibility.md) document the evidence used for device behavior.

The [Z-Mod integration](docs/moonraker.md) was inspired by ghzserg’s Z-Mod Printer Agent. The FlashForge Device Tab by UshMask and the AD5X LAN Device Bridge by ketchupadx informed the camera and light controls.

The [project filament comparison](docs/project.md) was inspired by [Kiln IFS Tool Map](https://github.com/kilnos-labs/kiln-orca) by kilnos-labs.

## Spooler integration and station codes (added 2026-12-28)

The [read-only Spooler stock display](docs/spooler.md) contains code adapted and copied from these works. Each file names its sources, the date and the changes.

- `src/flashforgecontrol/mesh.py` is an unmodified copy of `python/slim/mesh.py` from [Orca UI Foundation v6.1.1](https://github.com/bloodf/orca-ui-foundation/tree/v6.1.1), MIT License, Copyright (c) 2026 bloodf. The build checks that it matches the pinned package. The license text ships in the wheel as `Orca-UI-Foundation.txt`.
- `src/flashforgecontrol/spools.py` copies `norm_colour`, `to_lab`, `ciede2000`, `delta_e` and `material_key` from Orca UI Foundation v6.1.1 `python/slim/filmatch.py`, under the same MIT License, whose notice is repeated in that file. It adapts logic from [Kobra Control](https://github.com/bloodf/kobracontrol/tree/3dfc5e9600c9d3ecd26fdd5790aa1592884c7861) `peers.py` and `spooler_bridge.py` and from [U1 Control](https://github.com/bloodf/u1control/tree/1321e12636819c150947a26eaf1aeba33626df8d) `peers.py`, both GPL-3.0-only by Heitor Ramon Ribeiro (bloodf) and contributors. The session check of `read_profiles` is adapted from [Creality Control](https://github.com/bloodf/crealitycontrol/tree/5204c00c2f33f2e3daf747573ff942464366130d) `crealitycontrol/spools.py`, GPL-3.0-only by Heitor Ramon Ribeiro (bloodf). It reads the `spool_source` capability and `profiles.json` formats of [Spooler v0.48.4](https://github.com/bloodf/spooler/tree/v0.48.4), GPL-3.0-only, Copyright (C) 2026 Dan J Moore and Copyright (C) 2026 Heitor Ramon Ribeiro and Spooler contributors.
- `src/flashforgecontrol/agent.py` re-reads the active printer preset on each `pushall`, adapted from `send_message_to_printer` in [Creality Control](https://github.com/bloodf/crealitycontrol/tree/5204c00c2f33f2e3daf747573ff942464366130d) `crealitycontrol/agent.py`, GPL-3.0-only by Heitor Ramon Ribeiro (bloodf).
- `_station_stage` in `src/flashforgecontrol/core.py` is adapted from `_station_stage_text` in [copersdann/flashforge-ifs-orca](https://github.com/copersdann/flashforge-ifs-orca/blob/28ff3c02659e0c79a8c4f4374df231e8faf9e13f/plugin/flashforge_ifs.py#L214-L224), MIT License, Copyright (c) 2026 copersdann. Its full license text is in [licenses/flashforge-ifs-orca-LICENSE.txt](licenses/flashforge-ifs-orca-LICENSE.txt) and in the wheel. Stage labels follow the [Parallel-7 AD5X 1.2.1 reference](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_ad5x_1.2.1.yaml#L647-L656).
- The joint test runs Spooler's own producer, mesh and test loader from a separate Spooler source tree. No Spooler code is copied into this repository or the wheel.

The printer illustration, editable scene, icon and gallery layouts are original artwork by Heitor Ramon Ribeiro (bloodf), 2026. The dashboard uses simulated data. Flashforge AD5X and other product names and marks belong to their respective owners and identify compatible or depicted equipment. This project is independent of the manufacturers.
