# Changelog

## [0.1.0] - 2026-12-28

**First experimental preview.** Tests use simulated printers and a simulated OrcaSlicer host. Installation in OrcaSlicer and operation on real printers remain unverified. Use a trusted LAN and keep print controls disabled until you can check the printer in person.

- Use the same new icon in the OrcaSlicer tab, the dashboard and the plugin gallery.
- Monitor jobs, temperatures and filament slots over Flashforge LAN. Compare materials with the project and read Spooler stock.
- Check camera frames and confirm individual commands on supported stock firmware. Moonraker / Z-Mod is read-only.

### Fixed on 2026-12-28

- The Device tab rechecks the active printer and nozzle before delivering queued status updates. Switching to a different nozzle or editing an inherited nozzle no longer passes the previous nozzle's Spooler IDs through the UI queue.
- On hosts with a UI queue, a missing filament preset or a preset for a different system printer root now leaves that slot generic. Other valid slots keep their Spooler links.
- Queued status updates now discard stale Spooler links when a slot changes spools or filaments. Replacing the profile map invalidates all pending links until the next refresh, even when the printer and preset names stay the same.
- With presets per spool, fresh updates now keep a slot generic when Spooler reports a new filament before updating its preset map. The slot recovers on the next refresh with a matching map. Multiple spools of one filament keep their own verified presets.
