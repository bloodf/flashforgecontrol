# Flashforge Control

English · [Português brasileiro](README.pt-BR.md)

Monitor a Flashforge print over your local network from a page in OrcaSlicer. See the current layer, time left, temperatures and loaded materials without leaving the slicer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/flashforgecontrol-hero-dark-en.png">
  <img src="assets/readme/flashforgecontrol-hero-light-en.png" alt="Flashforge AD5X and the Flashforge Control dashboard with simulated data" width="100%">
</picture>

[Gallery](assets/orca-cloud) · [Editable Blender scene](assets/source/ad5x.blend)

Source preview. The illustration and simulated dashboard show the intended workflow. Installation in a running OrcaSlicer and operation on a physical printer still need validation.

## Build and test

Use Python 3.12, Node.js 24, npm and Google Chrome. Start at the repository root. Set `CHROME_PATH` if Chrome is in a nonstandard location.

```sh
cd ui
npm ci --ignore-scripts
npm run build
cd ..
python3 scripts/build.py
python3 -m unittest discover -s tests -v
```

In the OrcaSlicer plugin manager, choose **Install local plugin** and select `dist/flashforgecontrol_any.whl`. Enable the plugin. Open **Flashforge Control**. The checksum is in `dist/SHA256SUMS`. The wheel includes the offline Vue page and third-party licenses. The plugin uses the Python standard library and the OrcaSlicer API at runtime.

Tests use simulated printers and a local stand-in for the OrcaSlicer bridge. See the [validation checklist](docs/release.md).

## Setup

This page targets the local HTTP API on port 8898 used by the Adventurer 5M, 5M Pro, AD5X, Creator 5 and Creator 5 Pro. Fields and controls depend on the firmware.

1. Enable LAN-only mode on the printer. Note its private IPv4 address, serial number and check code.
2. Select **Add printer**, enter the name and connection details, then select **Save printer**. Allow the local connection in OrcaSlicer if prompted.
3. Use **Printers** to switch between saved devices. The visible page refreshes every 15 seconds. After an error, check the connection and select **Refresh**. **Remove printer** deletes the local entry and its saved credentials.

Use **Edit printer** to rename a saved entry. Leave the connection fields blank to keep the same endpoint and credentials. A changed printer or check code needs a fresh opt-in for controls.

## Check a print

- Follow elapsed and remaining time, layer, recent temperatures and individual tools when the printer reports them. The chart keeps up to 30 minutes while the page is active.
- Select **Load files** to search the printer's file list. Some models also report estimated print time, filament weight, tool count and station use. This list is read-only.
- Select **Read project filaments** to compare OrcaSlicer's configured materials and colors with the station. Repeat after editing the project. The plugin leaves presets and slot assignments unchanged. See [how this comparison works](docs/project.md).

Credentials are stored in the plugin's private storage file with owner-only file permissions where supported. Flashforge's API sends them as **unencrypted HTTP** on the local network. Use a trusted LAN. Connections bypass proxies, accept only private IPv4 addresses, and reject redirects. The plugin does not discover devices, send credentials to cloud services, or log credentials.

## Camera

Choose **Get camera frame** to fetch one JPEG from the selected printer at `http://<private-ip>:8080/?action=stream`. Enable **Refresh snapshots while visible** for a new frame after each successful dashboard refresh. Hiding the page or changing the job turns it off. The camera client rejects redirects, ignores proxies and printer-supplied URLs and sends no credentials. It stops after one frame, at 1 MiB, or after the read deadline. Camera availability varies by model and firmware.

## Printer commands

Pause, resume and cancel are disabled by default for each printer. Turn on **Enable commands for this printer** under **Printer controls** only when ready to test. Each action fetches the current print and asks for confirmation showing printer, job file and state. Confirmation expires after 30 seconds, can be used once, and is rejected if the printer, job, state or model changes, or if elapsed time or progress decreases. Both telemetry fields must be present on both fresh reads. Commands are never retried automatically. If a request times out, refresh and inspect the printer before acting again.

The protocol uses an empty job ID. The printer does not offer an atomic compare-and-command operation, so a print could change between the final status read and the command arriving. A same-file restart that has already reached the earlier counters, or stale telemetry returned by the printer itself, cannot be identified reliably because the API provides no verified job identity or sample timestamp. Check the physical printer before using controls. Commands have not been tested on physical hardware in this project.

## Device tab

The plugin page works independently in English and Brazilian Portuguese, with light, dark and narrow layouts. Keep your current print host if you only need the dashboard.

For the optional [**Device** tab](docs/device.md#connect-a-saved-printer) in OrcaSlicer 2.5.4, use a copy of your printer preset.

1. In **Preferences**, open **Developer** and find **Experimental Features**. Enable **Use printer agents instead of print hosts** only if you want to change how all non-Bambu printers receive jobs.
2. Edit the copy in Advanced mode. In **Basic information**, find the **Advanced** section and set **Printer Agent** to **Flashforge Control LAN**. Save the copy.
3. Select your printer in **Device**. Check that the name matches the one on the plugin page. To undo the test, restore the original preset and global preference.

The adapter reports status without scanning the network or editing your presets. **Send** and **Print** are unavailable. See [setup and workflow comparison](docs/device.md) and [firmware evidence](docs/compatibility.md).

The agent reports slots from the AD5X IFS or the Creator 5 series material station for [manual filament sync](docs/device.md#filament-sync). When you use **Synchronize filament list from AMS**, verify each position, color and profile in OrcaSlicer before slicing. An empty or unknown slot can receive a default profile from the slicer.

## Protocol and credits

- [OrcaSlicer Flashforge implementation](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/slic3r/Utils/Flashforge.cpp)
- [Flashforge API specifications](https://github.com/Parallel-7/flashforge-api-docs/tree/main/endpoints), including 5M 3.2.7, AD5X 1.2.1 and Creator 5 1.9.2.
- [AD5X Home Assistant configuration](https://github.com/Theliel/HomeAssistant-FlashForge-AD5X/blob/main/packages/ff_ad5x.yaml), which documents `jobCtl_cmd` with an empty `jobID`.
- [Spooler issue #236](https://github.com/bloodf/spooler/issues/236) and its Flashforge adapter and Creator 5 Pro fixtures, which informed status and slot parsing.
- [Orca UI Foundation](https://github.com/bloodf/orca-ui-foundation), pinned to v6.1.1.

## 🧩 More plugins by bloodf

| | Plugin | What it does | |
|:-:|---|---|---|
| <img src="https://raw.githubusercontent.com/bloodf/orca_organizer/main/assets/orca-cloud/orca_organizer-tile.png" alt="Organizer icon" width="40"> | 🧩 [Organizer](https://github.com/bloodf/orca_organizer) | Arrange parts by their real outline and fill a plate with more copies. | [Install](https://cloud.orcaslicer.com/p/5bf381fd42d4) |
| <img src="https://raw.githubusercontent.com/bloodf/embedder/main/assets/orca-cloud/embedder-tile.png" alt="Embedder icon" width="40"> | 🧲 [Embedder](https://github.com/bloodf/embedder) | Magnet and NFC pockets, with the pause at the right layer. | [Install](https://cloud.orcaslicer.com/p/58222d4f9e52) |
| <img src="https://raw.githubusercontent.com/bloodf/orca_print_calculator/main/assets/orca-cloud/orca_print_calculator-tile.png" alt="Print Calculator icon" width="40"> | 💰 [Print Calculator](https://github.com/bloodf/orca_print_calculator) | Price every plate: filament, energy, labour, fees and margin. | [Install](https://cloud.orcaslicer.com/p/521c07cf6de2) |
| <img src="https://raw.githubusercontent.com/bloodf/spooler/main/assets/orca-cloud/spooler-tile.png" alt="Spooler icon" width="40"> | 🧵 [Spooler](https://github.com/bloodf/spooler) | Your Spoolman stock inside OrcaSlicer, with what is left on each spool. | [Install](https://cloud.orcaslicer.com/p/50c35dcbd6f3) |
| <img src="https://raw.githubusercontent.com/bloodf/kobracontrol/main/assets/orca-cloud/kobracontrol-tile.png" alt="Kobra Control icon" width="40"> | 🟣 [Kobra Control](https://github.com/bloodf/kobracontrol) | Run your Anycubic printer from OrcaSlicer, over your LAN or Anycubic Cloud. | [Install](https://cloud.orcaslicer.com/p/59c786285255) |
| <img src="https://raw.githubusercontent.com/bloodf/u1control/main/assets/orca-cloud/u1control-tile.png" alt="U1 Control icon" width="40"> | 🔵 [U1 Control](https://github.com/bloodf/u1control) | Run the Snapmaker U1 from OrcaSlicer: toolheads, camera, files. | [Install](https://cloud.orcaslicer.com/p/55b8c347d443) |
| <img src="assets/orca-cloud/flashforgecontrol-tile.png" alt="Flashforge Control icon" width="40"> | 🟠 **Flashforge Control** · you are here | Monitor Flashforge prints, temperatures and filament slots over LAN. | |
| <img src="https://raw.githubusercontent.com/bloodf/crealitycontrol/main/assets/orca-cloud/crealitycontrol-tile.png" alt="Creality Control icon" width="40"> | 🟢 [Creality Control](https://github.com/bloodf/crealitycontrol) | Follow Creality prints and check CFS slots on supported firmware. | [Source](https://github.com/bloodf/crealitycontrol/tree/main) |

Each plugin works independently. Flashforge Control and Creality Control are available as source code.

## License and attribution

GPL-3.0-only. [License](LICENSE) and [third-party credits](NOTICE.md).

When distributing code, preserve the required notices. Mark and date changes and provide corresponding source when required. This also applies to AI-assisted adaptations. For independent work inspired by the project, I appreciate the optional credit “Inspired by [Flashforge Control](https://github.com/bloodf/flashforgecontrol) by bloodf”. See [AGENTS.md](AGENTS.md).
