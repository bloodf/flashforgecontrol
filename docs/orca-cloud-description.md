# Orca Cloud description

Draft for the Flashforge Control listing. The pictures are hosted on the repository's default branch. See [the asset list](release.md) before publishing.

```markdown
Monitor a Flashforge print over your local network from a page in OrcaSlicer. See the current layer, time left, temperatures and loaded materials without leaving the slicer.

[Source and setup guide](https://github.com/bloodf/flashforgecontrol)

This is a source preview with simulated data and an illustration of the Flashforge AD5X. Physical validation is pending. Use a trusted local network because the connections are unencrypted.

## Connect a printer

Enable LAN-only mode. Under **Add printer**, enter a name, the private IPv4 address, serial number and check code. Allow the local connection in OrcaSlicer. The printer must expose the HTTP API on port 8898. Firmware for the Adventurer 5M, 5M Pro, AD5X, Creator 5 and Creator 5 Pro varies.

![Adding a local printer](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-01-lan-en.png)

## Follow the job

Check the layer, progress, time left and temperatures. **Get camera frame** fetches one image on request if the printer exposes a compatible local MJPEG stream.

![Current print and progress](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-02-status-en.png)

## Check the filament

See filament colors and materials. The active slot is highlighted when the printer reports it.

![Reported filament slots](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-03-slots-en.png)

## Confirm each command

Controls start disabled. To enable pause, resume and cancel, choose **Enable commands for this printer** under **Printer controls**. Confirm the printer and current file within 30 seconds. The firmware does not provide an atomic job check. Inspect the printer before retrying. This page cannot start prints or upload files.

![Confirmation for the selected job](https://raw.githubusercontent.com/bloodf/flashforgecontrol/main/assets/orca-cloud/flashforgecontrol-feature-04-controls-en.png)

## More plugins by bloodf

[Organizer](https://cloud.orcaslicer.com/p/5bf381fd42d4) · [Embedder](https://cloud.orcaslicer.com/p/58222d4f9e52) · [Print Calculator](https://cloud.orcaslicer.com/p/521c07cf6de2) · [Spooler](https://cloud.orcaslicer.com/p/50c35dcbd6f3) · [Kobra Control](https://cloud.orcaslicer.com/p/59c786285255) · [U1 Control](https://cloud.orcaslicer.com/p/55b8c347d443)

Source only · [Creality Control](https://github.com/bloodf/crealitycontrol)
```
