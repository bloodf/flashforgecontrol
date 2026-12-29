# Changelog

## [0.1.1] - 2026-12-28

**Flashforge Control** monitors Flashforge printers over LAN. Moonraker and Z-Mod connections are read-only. Automated tests cover monitoring and command confirmations. Use a trusted LAN and keep controls disabled until you can check the printer in person. [Send feedback](https://github.com/bloodf/flashforgecontrol/issues).

- Concurrent windows now compare saved revisions under a file lock. A conflicting edit reloads current settings and asks you to try again. Commands recheck the saved printer and authorization before preparation and dispatch.
- Confirmations check the execution ID when available. Without one, a possible restart of the same file requires a new preparation, including short or paused jobs.
- Network deadlines cover slow responses and both Moonraker reads. Uncertain commands are never retried automatically.
- Device keeps generic profiles when OrcaSlicer cannot queue live preset checks. The local mesh publishes printer names and removes them on unload. Use a unique name for each physical printer across all windows and plugins.
- Temperature filters reject implausible values. Single-nozzle printers keep usable scalar readings when indexed data is incomplete.
- The dashboard shows sample age and expires live indicators, temperatures, slots and commands together. File and camera errors no longer stop status polling.
- Loading, unreadable settings and an empty printer list have distinct states. Retry after restoring access or a valid backup. Invalid settings are preserved.
- English and Brazilian Portuguese guidance explains firmware support and target checks. Help and section labels are larger with improved light-theme contrast.
- Camera tests now wait for the simulated reply and verify that capture stops on a job change or refusal.

## [0.1.0] - 2026-12-28

**First release.** Use a trusted LAN and keep print controls disabled until you can check the printer in person.

- Use the same new icon in the OrcaSlicer tab, the dashboard and the plugin gallery.
- Monitor jobs, temperatures and filament slots over Flashforge LAN. Compare materials with the project and read Spooler stock.
- Check camera frames and confirm individual commands on supported stock firmware. Moonraker / Z-Mod is read-only.

### Fixed on 2026-12-28

- The Device tab rechecks the active printer and nozzle before delivering queued status updates. Switching to a different nozzle or editing an inherited nozzle no longer passes the previous nozzle's Spooler IDs through the UI queue.
- On hosts with a UI queue, a missing filament preset or a preset for a different system printer root now leaves that slot generic. Other valid slots keep their Spooler links.
- Queued status updates now discard stale Spooler links when a slot changes spools or filaments. Replacing the profile map invalidates all pending links until the next refresh, even when the printer and preset names stay the same.
- With presets per spool, fresh updates now keep a slot generic when Spooler reports a new filament before updating its preset map. The slot recovers on the next refresh with a matching map. Multiple spools of one filament keep their own verified presets.
