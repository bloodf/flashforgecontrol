# Release, validation and artwork

For 0.1.1, run the [build and tests](../README.md#build-and-test), `sh scripts/check-privacy.sh`, `python3 scripts/check_release.py v0.1.1` and `(cd dist && sha256sum -c SHA256SUMS)`. Automated tests cover simulated printer and host responses. Record hardware results separately by model and firmware. Follow [Later releases](#later-releases) for an existing listing.

## First release and registration (0.1.0)

1. Review the [build and tests](../README.md#build-and-test) on the intended commit. Check the [listing draft](orca-cloud-description.md) and [artwork](#artwork).
2. For a new listing leave the Actions variable `ORCA_CLOUD_PUBLISH_URL` unset. Publish the GitHub release for the reviewed tag `v0.1.0` with the release notes from [CHANGELOG.md](../CHANGELOG.md). A tag push or draft alone cannot trigger publication.
3. Wait for **Publish release**. It runs CI, attests `flashforgecontrol_any.whl` and attaches it and `SHA256SUMS` to GitHub. The first run explicitly skips Orca Cloud without a connected listing. Download both files into one folder and run `sha256sum -c SHA256SUMS` and `gh attestation verify flashforgecontrol_any.whl -R bloodf/flashforgecontrol`.
4. In the owner's account, open [Plugins > Shared > +](https://cloud.orcaslicer.com/wiki/#plugins-create-a-plugin). Upload the verified `flashforgecontrol_any.whl` and enter `0.1.0`. Use the English listing text, the tile PNG and release notes. Review the minimum OrcaSlicer version and visibility. **Create plugin** publishes immediately. **Public plugin** controls discovery in Plugin Hub.
5. Open [Edit plugin > GitHub publishing](https://cloud.orcaslicer.com/wiki/#publish-from-github), connect `bloodf/flashforgecontrol` and copy **Release workflow URL for this plugin** into the repository Actions variable `ORCA_CLOUD_PUBLISH_URL`. Use the full plugin-specific URL under `https://api.orcaslicer.com/api/v1/plugin-publish/plugins/`. The old generic endpoint cannot establish a new connection. Do not replay 0.1.0 after registering it.

## Later releases

Use a numeric `vX.Y.Z` tag strictly above the current Cloud version. Match `pyproject.toml`, plugin `VERSION`, UI package and lockfile, and the wheel metadata. Add one `## [X.Y.Z] - YYYY-MM-DD` section with 1–4000 characters of notes. Review the listing separately when the version changes.

Publishing a GitHub release, including a published pre-release, triggers the workflow. The build has read-only repository access. The upload and Cloud jobs run no repository code. They check the transferred wheel against its checksum. The Cloud job sends the same wheel and changelog with a short-lived GitHub OIDC token for `orcacloud`. Only HTTP 201 confirms acceptance. If it fails, check the connection, version and Cloud listing before retrying only the failed job. Existing GitHub assets are never overwritten.

## Before testing a printer

1. Run the [build and tests](../README.md#build-and-test) and `sh scripts/check-privacy.sh` in a clean checkout. Check `dist/SHA256SUMS` against the generated wheel.
2. Install the wheel from a file in OrcaSlicer with the Pages API enabled. Open **Flashforge Control**. Test both languages, light and dark mode, the smallest expected page width and keyboard navigation.
3. With permission from the operator, connect a test printer on a trusted local network. Decline the first permission prompt and verify recovery. Check that a different saved printer cannot inherit controls or stale data.
4. Confirm LAN-only mode and compare the layer, temperatures, remaining time and slot colors to the printer. Check the manual camera image only if MJPEG is supported. Test missing counters and a same-name restart before using controls.
5. Use an operator-approved, disposable print. Keep controls off until ready. Dismiss a confirmation and let another expire after 30 seconds. Neither should send a command. Verify pause and resume on the intended print. Only test cancellation when explicitly permitted. Check the printer after a lost response before doing anything else.
6. Record model, firmware, OS, OrcaSlicer version, plugin commit and results. Remove addresses, credentials, identifiers, personal filenames and camera images from public reports. Label each result as simulated or observed on hardware.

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

The Flashforge AD5X is an original Blender illustration based on the printer's appearance. The illustration identifies the model shown. Product and company names identify the depicted equipment. No endorsement is implied.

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
