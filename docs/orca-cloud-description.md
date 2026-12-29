# Orca Cloud description

Draft for the Flashforge Control listing. The pictures are hosted on the repository's default branch. See [the asset list](release.md) before publishing.

```markdown
Monitor a Flashforge print over your local network from a page in OrcaSlicer. See the current layer, time left, temperatures and loaded materials without leaving the slicer.

Automated tests cover monitoring, command confirmations and Spooler integration. [Share your experience](https://github.com/bloodf/flashforgecontrol/issues) with your printer model and firmware version. Omit addresses, credentials and personal files. Check the printer in person before enabling controls.

[Source and setup guide](https://github.com/bloodf/flashforgecontrol)

The images show sample data and an illustration of the Flashforge AD5X. Use a trusted local network because the connections are unencrypted.

## Connect a printer

Enable LAN-only mode. Under **Add printer**, enter a name unique to this physical printer across all windows and plugins, the private IPv4 address, serial number and check code. Allow the local connection in OrcaSlicer. The printer must expose the HTTP API on port 8898. Firmware for the Adventurer 5M, 5M Pro, AD5X, Creator 5 and Creator 5 Pro varies.

![Adding a local printer](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-01-lan-en.png)

On modified firmware, choose **Moonraker / Z-Mod (read only)** and enter the private IPv4 address and Moonraker port. This mode reads status and up to 16 material positions without camera, files or commands.

## Follow the job

Check the layer, elapsed time, time left and up to 30 minutes of temperature readings. The panel shows a local finish estimate while printing. On stock firmware, **Load files** searches the printer's file list. **Get camera frame** fetches a single image from a compatible MJPEG stream. Enable **Refresh snapshots while visible** to follow the print. Compatible OrcaSlicer builds can also show a saved printer in **Device** with the flashforgecontrol agent.

![Current print and progress](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-02-status-en.png)

Enlarge the preview or opt into a five-second refresh. The preview stops when the page is hidden or the panel detects a job change. It checks the job ID when available. Without one, it stops if elapsed time allows a restart. Reused IDs can hide a restart.

## Check the filament

See the materials, colors and active slot reported by the printer. Choose **Read project filaments** to see all station positions with the same material and RGB color. The plugin leaves your presets and slot assignments unchanged.

![Reported filament slots](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-03-slots-en.png)

## Confirm each command

Controls start disabled. On supported stock printers, confirm a light change and check the state reported after the command. To enable pause, resume and cancel, choose **Enable commands for this printer** under **Printer controls**. Confirm the printer and current file within 30 seconds. The firmware does not provide an atomic job check. Inspect the printer before retrying. This page cannot start prints or upload files.

![Confirmation for the selected job](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-04-controls-en.png)

## More plugins by bloodf

[Organizer](https://cloud.orcaslicer.com/p/5bf381fd42d4) · [Embedder](https://cloud.orcaslicer.com/p/58222d4f9e52) · [Print Calculator](https://cloud.orcaslicer.com/p/521c07cf6de2) · [Spooler](https://cloud.orcaslicer.com/p/50c35dcbd6f3) · [Kobra Control](https://cloud.orcaslicer.com/p/59c786285255) · [U1 Control](https://cloud.orcaslicer.com/p/55b8c347d443)

[Creality Control](https://cloud.orcaslicer.com/p/5074c5e93708)
```
