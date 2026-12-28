# Validation and artwork

This repository publishes source and artwork. Its CI verifies the build and runs tests with simulated printers. It does not tag, upload a release or publish to Orca Cloud.

## Before testing a printer

1. Run the [build and tests](../README.md#build-and-test) and `sh scripts/check-privacy.sh` in a clean checkout. Check `dist/SHA256SUMS` against the generated wheel.
2. Install the wheel from a file in OrcaSlicer with the Pages API enabled. Open **Flashforge Control**. Test both languages, light and dark mode, the smallest expected page width and keyboard navigation.
3. With permission from the operator, connect a test printer on a trusted local network. Decline the first permission prompt and verify recovery. Check that a different saved printer cannot inherit controls or stale data.
4. Confirm LAN-only mode and compare the layer, temperatures, remaining time and slot colors to the printer. Check the manual camera image only if MJPEG is supported. Test missing counters and a same-name restart before using controls.
5. Use an operator-approved, disposable print. Keep controls off until ready. Dismiss a confirmation and let another expire after 30 seconds. Neither should send a command. Verify pause and resume on the intended print. Only test cancellation when explicitly permitted. Check the printer after a lost response before doing anything else.
6. Record model, firmware, OS, OrcaSlicer version, plugin commit and results. Remove addresses, credentials, identifiers, personal filenames and camera images from public reports. A simulated test run cannot confirm hardware behavior.

## Integration checks

- Test the [Device setup](device.md) on a compatible host. Record the original global routing preference and preset. Test a fresh copy with the saved host and port, then a previously bound printer. Verify that **Flashforge Control LAN** appears under **Plugins** in **Printer Agent**. Restore the original settings after testing. Compare the Page and Device selections, change a saved address, switch devices and disconnect during a refresh. Check that the wrong device never receives status or controls. Confirm that a Pages-only host still opens the dashboard.
- Read files and project filaments, then change the project and read again. Verify that duplicate material and RGB pairs list every physical position. Remove a spool and verify the result updates. Check that no assignments or profiles change. Compare temperature trends with current readings.
- In a disposable project, check [filament sync](device.md#filament-sync) against the printer before applying any changes. Test an empty IFS slot, an unrecognized spool and a Creator tool change. Confirm that the host clears disconnected slots. Review any placeholder or default preset before slicing.
- With a compatible camera, test a manual image and opt into automatic snapshots. Hide the page, disconnect and switch jobs. Confirm that an old frame cannot reappear.
- Check T0–T3 against the printer's tool labels where available. Compare a known empty slot with the dashboard. Verify that neither Send nor Print transfers a file.
- Check that a manual preview survives a poll and expires after 30 seconds. Test an idle camera image, 15-second and 5-second updates, expanded view, Escape and hidden-page cleanup. Compare the local finish estimate across midnight.
- With the operator's approval, verify light opt-in, cancellation and state readback against the actual lamp. A missing readback must not trigger a repeat.
- For Moonraker, check the configured port, permission denial, standby and the reported extruder. Compare sparse positions and AFC sensor readings against the machine. Confirm that camera, file and command controls are absent.

## Artwork

The Flashforge AD5X is an original Blender illustration based on the printer's appearance. It does not demonstrate hardware compatibility. Product and company names identify the depicted equipment. No endorsement is implied.

| File relative to `assets/` | Use | Size |
|---|---|---|
| `orca-cloud/flashforgecontrol-tile.svg` and `-tile.png` | Plugin artwork | SVG and 512 × 512 |
| `orca-cloud/flashforgecontrol-main-en.png` | Wide cover | 1600 × 900 |
| `orca-cloud/flashforgecontrol-main-square-en.png` | Square cover | 900 × 900 |
| `orca-cloud/flashforgecontrol-feature-01-lan-en.png` | Connection | 1600 × 900 |
| `orca-cloud/flashforgecontrol-feature-02-status-en.png` | Print status | 1600 × 900 |
| `orca-cloud/flashforgecontrol-feature-03-slots-en.png` | Filament | 1600 × 900 |
| `orca-cloud/flashforgecontrol-feature-04-controls-en.png` | Confirmation | 1600 × 900 |
| `readme/flashforgecontrol-hero-*.png` | English and Brazilian Portuguese, dark and light | 1600 × 900 |
| `social/flashforgecontrol-social-preview-en.png` | Social preview | 1280 × 640 |

After building the UI, run `node ui/artwork.mjs` at the repository root. Chrome captures the compiled page against local fixtures and generates the PNGs and the 40 × 40 icon packaged with the plugin. It does not contact a printer. Rebuild the wheel after changing the icon.

To edit the printer illustration, open [the source scene](../assets/source/ad5x.blend) in Blender 5.3. The camera, lights and materials are included. Render a transparent PNG using the saved settings. Crop the image with ImageMagick and regenerate the artwork.

```sh
magick render.png -trim +repage -bordercolor none -border 8 -strip -depth 8 -define png:compression-level=9 assets/source/ad5x.png
node ui/artwork.mjs
```

[Orca Cloud description draft](orca-cloud-description.md)
