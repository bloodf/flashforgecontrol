# Changelog

## Unreleased (0.1.0)

### Fixed on 2026-12-28

- The Device tab rechecks the active printer and nozzle before delivering queued status updates. Switching to a different nozzle or editing an inherited nozzle no longer passes the previous nozzle's Spooler IDs through the UI queue.
- On hosts with a UI queue, a missing filament preset or a preset for a different system printer root now leaves that slot generic. Other valid slots keep their Spooler links.
