# Moonraker and Z-Mod monitoring

Add a printer in Flashforge Control and choose **Moonraker / Z-Mod (read only)** as the connection type. Enter its private IPv4 address and the configured Moonraker HTTP port (commonly 7125). Grant OrcaSlicer's network permission when prompted. Only one saved printer can use a given IP. To change protocols on the same IP, note your settings and credentials first. Removing the previous profile deletes its saved credentials. Add a new profile with the desired protocol.

The plugin reads `/printer/objects/list` and `/printer/objects/query` over HTTP for status, temperatures, progress and available Z-Mod material slots. It does not discover printers, fall back between protocols, send printer commands, upload files, list files or access a camera. Moonraker authentication and API keys are not supported; an endpoint requiring them will deny access. HTTP is unencrypted, so use this mode only on a trusted local network.

When Z-Mod reports a valid `color_limit` from 1 through 16 and valid physical slot IDs, the display preserves gaps and unknown values. Invalid or unsupported slot data is omitted rather than guessed or truncated. With [Spooler](spooler.md), a spool located at one of those positions shows "The printer doesn't report this position" and no spool. Moonraker reports no station operation, so the "Station readings held" text is never used for it. Orca's Device view groups physical slots in sets of four. Availability depends on the objects and fields exposed by the installed configuration.

The panel uses Klipper's [toolhead.extruder](https://www.klipper3d.org/Status_Reference.html#toolhead) to mark the active nozzle. A missing tool reading never selects another tool by default. An unambiguous single extruder can supply the Device temperature without a tool selection. The Z-Mod active material is independent of that reading.

An advertised AFC lane needs both preparation and load sensors plus valid material data to count as loaded. If the lane is missing from the query, it does not count as ready. Review all positions before synchronizing in OrcaSlicer.

This integration has been tested with simulated responses; operation with a physical Moonraker/Z-Mod printer and OrcaSlicer host has not been verified. See the [Moonraker printer object API](https://moonraker.readthedocs.io/en/latest/external_api/printer/) for the protocol.
