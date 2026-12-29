# FlashForge LAN compatibility

The LAN implementation uses authenticated HTTP requests to a configured private IPv4 address on port 8898. The public API descriptions below cover Adventurer 5M firmware 3.2.7, AD5X firmware 1.2.1 and Creator 5 firmware 1.9.2. They are protocol references, not a guarantee for every firmware version or model. LAN mode and valid serial number and check code are required.

For installations exposing Moonraker, see [Moonraker and Z-Mod monitoring](moonraker.md). The following HTTP endpoints refer to stock firmware.

## Read-only data

A page request has a 10-second network budget, including both Moonraker queries or the final status read and command. A camera frame has at most five seconds. After 30 seconds or when the page is hidden, the dashboard drops live indicators, readings and command availability. A failed file list does not stop status polling.

The plugin serializes settings changes across processes. If another window changed the revision, review the new settings and repeat the edit. If settings cannot be read, preserve `printers.json`, check access and restore a valid backup before retrying.

## Print confirmation

The plugin checks the saved printer and command permission before preparation and again at dispatch. It compares the model, product ID, state, file and nondecreasing counters. A nonempty, nonzero `jobID` in telemetry is treated as an execution ID and must match on both reads. Without it, the second duration must exceed the monotonic interval since preparation began by more than one second. It cannot advance faster than that interval plus one second. This allows one tick of rounding and a stopped counter during pause. It assumes the firmware counts elapsed seconds from the start of each run. Check the target in person because firmware can return stale data and the command cannot atomically check the job.

## Status fields

`/detail` provides status and telemetry. The reported remaining and elapsed times (`estimatedTime` and `printDuration`) are seconds. `remainingDiskSpace` is exposed as a number without a unit because the referenced specifications do not establish one. Telemetry may be absent or invalid. A third-party Creator 5 integration reports that idle or non-job fields may contain stale or garbage values; treat them as printer-reported information, not proof of an active job.

`/gcodeList` returns stored file names. Creator 5 documentation shows names; AD5X documentation also describes optional detail records containing print time in seconds, filament weight in grams, tool count and material-station use. The implementation accepts a name list, a detail list, or both. It rejects inconsistent names or metadata, duplicate or unsafe names, more than 512 entries, and responses larger than 1 MiB. Optional metadata may be unavailable. Bounds on metadata are defensive validation limits, not printer specifications.

Protocol response code 1 indicates a credential mismatch. Codes -1, -2, 2 and 3 indicate a parameter error, LAN mode disabled, printer busy and file not found respectively; they are not treated as credential failures. HTTP 401 and 403 are treated as authentication failures. Unknown response codes are rejected.

Only explicit `open` and `close` values are displayed for `lightStatus` and `doorStatus`. A closed door report is not a safety interlock. The panel shows `currentPrintSpeed` without guessing its unit or substituting a speed multiplier.

## Chamber light

The 5M and Creator 5 specifications describe `lightControl_cmd`. The [AD5X LAN bridge](https://github.com/ketchupadx/orca-adx-plugin) also uses this command. The panel requires a recognized model, a known light state and explicit command opt-in. It rechecks the original state, model and product ID after confirmation and sends the desired state once. A successful response alone does not verify the lamp. The next status read must report the requested state. A slow firmware update can therefore appear unconfirmed.

## Upload and validation limits

No upload transport is provided by this implementation. Public integrations describe HTTP multipart upload, but overwrite and atomic collision behavior are not established. One third-party implementation restricts its upload to Adventurer 5M non-Pro; another reports Creator 5 extracts 3MF files on the printer and may retain material mappings. Orca-Flashforge also contains a separate TCP console upload path. These reports do not establish safe or compatible upload behavior across models.

The implementation has been checked with simulated responses. No physical printer, LAN discovery, firmware behavior, or Orca runtime integration was verified by those tests.

## Pinned public references

- [Adventurer 5M API, firmware 3.2.7](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_5m_3.2.7.yaml)
- [AD5X API, firmware 1.2.1](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_ad5x_1.2.1.yaml)
- [Creator 5 API, firmware 1.9.2](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_creator5_1.9.2.yaml)
- [Creator 5 integration and firmware observations](https://github.com/ben0551/orca-flashforge-c5/blob/50107713d616d25c9768587c9e95a8cead5059a6/flashforge-c5_any.py)
- [FlashForge Device Tab integration](https://github.com/UshMask/flashforge-device-tab/blob/f86bb181d177af09fb2d3a0f7c7b17a7edb208dc/flashforge_device_tab.py)
- [Orca-Flashforge TCP print host](https://github.com/FlashForge/Orca-Flashforge/blob/c45cc8216c184574c36873314ae7caea67c7a1ad/src/slic3r/Utils/Flashforge.cpp)

## Filament slots

[AD5X IFS](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_ad5x_1.2.1.yaml#L635-L673) and [Creator 5 stations](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_creator5_1.9.2.yaml#L642-L696) use four positions. The Device agent requires a four-slot count or four distinct physical positions. It maps slot IDs 1–4 to tray IDs 0–3. Only an explicit `hasFilament: true` counts as loaded. The dashboard distinguishes an empty slot from a missing material label.

The agent withholds station data when a load slot or operation step is active. The dashboard explains the hold with the raw codes, naming only the [documented AD5X actions](spooler.md#station-operation-codes). The AD5X must report an idle action if present. Creator 5 Pro may omit `hasMatlStation` and reports actions 4 and 5 during normal print and completion in the [sample reports](../tests/flashforge_detail.json). A recognized material name and a full `#RRGGBB` color are required for a [generic profile suggestion](device.md#filament-sync). No legacy filament string or nozzle index is used to assign a station slot.

## Material and temperature telemetry

The page and Device accept current and target readings from 0 to 500 °C for tools, 0 to 200 °C for the bed and 0 to 150 °C for the chamber, inclusive. These are plausibility filters for telemetry. Firmware controls thermal safety. With `nozzleCnt=1`, a missing or invalid first array value falls back independently to `rightTemp` or `rightTargetTemp`. Multiple tools never imply an active nozzle.

The AD5X and Creator 5 references describe `matlStationInfo.slotInfos` with 1-based slot IDs; Creator 5 documents `currentSlot` 0 as none. A slot explicitly reported empty is displayed without material, color or an active indication, even if the other fields contain stale values. Conflicting duplicate IDs are omitted. The Creator 5 Pro samples in the sibling Spooler fixture include four independently identified slots and semicolon-separated legacy filament strings. Neither the API descriptions nor that observation establish a reliable legacy-string-to-slot mapping when station records are missing, so multi-tool material fallback is omitted rather than guessed.

Creator 5 documents `nozzleTemps` and `nozzleTargetTemps` as T0–T3 and identifies the scalar right/left temperatures as legacy. Each available indexed current or target is shown under its tool index. The Device adapter does not present T0 as the active nozzle when the selected tool is unknown. If indexed readings are missing for a reported multi-nozzle printer, the legacy scalar readings are not assigned to tools. The sibling Spooler fixture is a local example, not independent hardware validation by this plugin. These safeguards are tested with simulated input and do not establish behavior on every firmware.
