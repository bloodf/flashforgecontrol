# Flashforge Control

English · [Português brasileiro](README.pt-BR.md)

Monitor a Flashforge print over your local network from a page in OrcaSlicer. See the current layer, time left, temperatures and loaded materials without leaving the slicer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/flashforgecontrol-hero-dark-en.png">
  <img src="assets/readme/flashforgecontrol-hero-light-en.png" alt="Flashforge AD5X and the Flashforge Control dashboard with sample data" width="100%">
</picture>

[Gallery](assets/orca-cloud) · [Editable Blender scene](assets/source/ad5x.blend)

Automated tests cover monitoring, command confirmations and Spooler integration. [Share your experience](https://github.com/bloodf/flashforgecontrol/issues) with your printer model and firmware version. Omit addresses, credentials and personal files. Check the printer in person before enabling controls.

[Install Flashforge Control on Orca Cloud](https://cloud.orcaslicer.com/p/56f58e9e5a45). In OrcaSlicer 2.5.4 or later, open **Plugins**, refresh the list and enable **Flashforge Control**.

## Build and test

Use Python 3.12, Node.js 24, npm and Google Chrome. Start at the repository root. Set `CHROME_PATH` if Chrome is in a nonstandard location.

```sh
cd ui
npm ci --ignore-scripts
npm run build
cd ..
python3 scripts/build.py
SPOOLER_SRC=/path/to/spooler-v0.48.5 python3 -m unittest discover -s tests -v
```

Set `SPOOLER_SRC` to a checkout or archive of [Spooler v0.48.5](https://github.com/bloodf/spooler/tree/v0.48.5) to run the same joint test as CI.

In the OrcaSlicer plugin manager, choose **Install local plugin** and select `dist/flashforgecontrol_any.whl`. Enable the plugin. Open **Flashforge Control**. The checksum is in `dist/SHA256SUMS`. The wheel includes the offline Vue page and third-party licenses. The plugin uses the Python standard library and the OrcaSlicer API at runtime.

Automated tests exercise the printer protocols and OrcaSlicer bridge with simulated responses. See the [setup checklist](docs/release.md).

## Setup

This page targets the local HTTP API on port 8898 used by the Adventurer 5M, 5M Pro, AD5X, Creator 5 and Creator 5 Pro. Fields and controls depend on the firmware.

1. Enable LAN-only mode on the printer. Note its private IPv4 address, serial number and check code.
2. Select **Add printer**, enter the name and connection details, then select **Save printer**. Allow the local connection in OrcaSlicer if prompted.
3. Use **Printers** to switch between saved devices. The visible page refreshes every 15 seconds. After an error, check the connection and select **Refresh**. **Remove printer** deletes the local entry and its saved credentials.

Use **Edit printer** to rename a saved entry. Leave the connection fields blank to keep the same endpoint and credentials. A changed printer or check code needs a fresh opt-in for controls.

For modified firmware, choose **Moonraker / Z-Mod (read only)** when adding a printer. Supply the private IPv4 address and Moonraker port. This mode reads Klipper status and up to 16 Z-Mod slots. It has no camera, file browser or commands. See [connection limits and slot reporting](docs/moonraker.md).

## Check a print

- Follow elapsed and remaining time, layer, recent temperatures and individual tools when the printer reports them. The chart keeps up to 30 minutes while the page is active.
- **Estimated finish** uses local time and the current remaining-time reading. The date appears when a print crosses midnight. The estimate disappears when the reading expires or the job stops printing.
- Stock firmware can also report the door, chamber light and speed. The speed has no assumed unit. The panel shows individual tool readings without inferring the active nozzle from a material slot.
- On stock firmware, select **Load files** to search the printer's file list. Some models also report estimated print time, filament weight, tool count and station use. This list is read-only.
- Select **Read project filaments** to see every station slot with the same material and exact RGB color. Repeat after editing the project. The plugin leaves presets and slot assignments unchanged. See [how this comparison works](docs/project.md).

Credentials are stored in the plugin's private storage file with owner-only file permissions where supported. Flashforge's API sends them as **unencrypted HTTP** on the local network. Use a trusted LAN. Connections bypass proxies, accept only private IPv4 addresses, and reject redirects. The plugin does not discover devices, send credentials to cloud services, or log credentials.

## Camera

Choose **Get camera frame** to fetch one JPEG from the selected printer at `http://<private-ip>:8080/?action=stream`. Enable **Refresh snapshots while visible** for a new frame after each successful dashboard refresh. Hiding the page or detecting a job change turns it off. The camera client rejects redirects, ignores proxies and printer-supplied URLs and sends no credentials. It stops after one frame, at 1 MiB, or after the read deadline. Camera availability varies by model and firmware.

On stock firmware, choose **Faster preview (every 5 seconds)** to shorten the 15-second interval. Open **Enlarge camera preview** and press Escape to return. The page checks the printer again after each image. A manual preview keeps its timestamp across status updates and expires after 30 seconds. A failed read stops automatic updates. The panel stops if the reported job ID changes or disappears. Without an ID, it stops if elapsed time allows a restart. Firmware that reuses IDs can hide a restart. While printing or paused, the check needs the file name and elapsed time.

## Printer commands

Pause, resume and cancel are disabled by default for each printer. Turn on **Enable commands for this printer** under **Printer controls** when you can verify the printer in person. Each action fetches the current print and asks for confirmation showing printer, job file and state. Confirmation expires after 30 seconds, can be used once, and is rejected if the printer, job, state or model changes, or if elapsed time or progress decreases. Both telemetry fields must be present on both fresh reads. Commands are never retried automatically. If a request times out, refresh and inspect the printer before acting again.

On supported stock printers reporting the chamber light, use **Turn on chamber light** or **Turn off chamber light**. Confirm the printer and light state within 30 seconds. The plugin checks the state again before sending, sends once and reads it back. If the state does not match, check the printer before trying again.

When firmware reports a stable execution ID, it must match on both reads. Otherwise the plugin checks whether a new run of the same file could fit in the time since preparation began. If it could, prepare again. The command itself uses an empty job ID. Firmware may return stale data, and a print can change after the final read. Check the physical printer before confirming.

## Device tab

The plugin page works independently in English and Brazilian Portuguese, with light, dark and narrow layouts. Keep your current print host if you only need the dashboard.

For the optional [**Device** tab](docs/device.md#connect-a-saved-printer) in OrcaSlicer 2.5.4, use a copy of your printer preset.

1. Before enabling agents, open **Connection** on the copy. In **Physical Printer**, set **Hostname, IP or URL** to the saved printer’s private IPv4 address and port (`IP:port`). Use `8898` for stock firmware or the saved Moonraker port (usually `7125`). Save the copy. Skip this step if the printer is already bound to this agent.
2. In **Preferences**, open **Developer** and find **Experimental Features**. Enable **Use printer agents instead of print hosts** only if you want to change how all non-Bambu printers receive jobs.
3. Edit the copy in Advanced mode. In **Basic information**, find the **Advanced** section and set **Printer Agent** to **Flashforge Control LAN**. Save the copy.
4. Select your printer in **Device**. OrcaSlicer may show the address as the name. Check the IP and port against the plugin page. To undo the test, restore the original preset and global preference.

The adapter reports status without scanning the network or editing your presets. **Send** and **Print** are unavailable. See [setup and workflow comparison](docs/device.md) and [firmware evidence](docs/compatibility.md).

The agent reports slots from the AD5X IFS or the Creator 5 series material station for [manual filament sync](docs/device.md#filament-sync). When you use **Synchronize filament list from AMS**, verify each position, color and profile in OrcaSlicer before slicing. An empty or unknown slot can receive a default profile from the slicer.

## Spool details with Spooler

With [Spooler](https://github.com/bloodf/spooler) loaded in the same OrcaSlicer, the Materials card shows the spool number, name and grams left beside each slot whose spool has the Spoolman location `<printer name> A<n>` (n = 1–16, the printer's own slot number). **Give each physical printer a unique name across all OrcaSlicer windows, plugins and Spoolman. The local mesh cannot detect duplicates in other processes.** Flashforge Control only reads Spooler's stock. It never writes to Spoolman, links spools or books usage. When the station is busy, the stock is older than 2 minutes, data conflicts or anything is uncertain, the slot shows no spool and the Device tab keeps the generic profile. The printer reports no spool ID, so two spools of the same material and a similar color swapped between slots look unchanged: check them at the printer after moving spools. Without Spooler, everything else works as before. Without a UI queue, Device uses generic profiles. See [how it works and its limits](docs/spooler.md).

## Protocol and credits

- [OrcaSlicer Flashforge implementation](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/slic3r/Utils/Flashforge.cpp)
- [Flashforge API specifications](https://github.com/Parallel-7/flashforge-api-docs/tree/main/endpoints), including 5M 3.2.7, AD5X 1.2.1 and Creator 5 1.9.2.
- [AD5X Home Assistant configuration](https://github.com/Theliel/HomeAssistant-FlashForge-AD5X/blob/main/packages/ff_ad5x.yaml), which documents `jobCtl_cmd` with an empty `jobID`.
- [Spooler issue #236](https://github.com/bloodf/spooler/issues/236) and its Flashforge adapter and Creator 5 Pro fixtures, which informed status and slot parsing.
- [Orca UI Foundation](https://github.com/bloodf/orca-ui-foundation), pinned to v6.1.1. Its plugin mesh is bundled unchanged, and its color difference code is copied, both under the MIT License.
- [Kobra Control](https://github.com/bloodf/kobracontrol) and [U1 Control](https://github.com/bloodf/u1control) by bloodf, whose Spooler stock readers were adapted for the [Spooler integration](docs/spooler.md), [Creality Control](https://github.com/bloodf/crealitycontrol) by bloodf, whose Spooler session check and preset re-read on `pushall` were adapted for the Device tab, and [Spooler](https://github.com/bloodf/spooler) by Dan J Moore, Heitor Ramon Ribeiro and contributors, whose published formats it reads and whose walk to a preset's system printer preset was adapted for the Device tab.
- [copersdann/flashforge-ifs-orca](https://github.com/copersdann/flashforge-ifs-orca) by copersdann (MIT), whose station stage text was adapted to explain held station readings.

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
| <img src="https://raw.githubusercontent.com/bloodf/crealitycontrol/main/assets/orca-cloud/crealitycontrol-tile.png" alt="Creality Control icon" width="40"> | 🟢 [Creality Control](https://github.com/bloodf/crealitycontrol) | Follow Creality prints and check CFS slots on supported firmware. | [Install](https://cloud.orcaslicer.com/p/5074c5e93708) |

Each plugin works independently.

## License and attribution

GPL-3.0-only. [License](LICENSE) and [third-party credits](NOTICE.md).

When distributing code, preserve the required notices. Mark and date changes and provide corresponding source when required. This also applies to AI-assisted adaptations. For independent work inspired by the project, I appreciate the optional credit “Inspired by [Flashforge Control](https://github.com/bloodf/flashforgecontrol) by bloodf”. See [AGENTS.md](AGENTS.md).
