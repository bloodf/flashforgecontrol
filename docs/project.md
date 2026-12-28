# Project filament read

`project.read(orca.host)` reads the merged OrcaSlicer configuration when the operator requests it. Call it on the Orca UI thread. It returns `status` (`ok`, `unavailable`, or `invalid`) and `slots`, ordered and numbered from 1. Each slot has `material` and `color`; an unknown or invalid color is an empty string. Missing values do not shift other slots. The helper reads only `filament_type` and `filament_colour`; it does not open files, contact a printer, change presets, or create mappings.

These are configured project slots, not proof that a particular plate uses them, that a physical station slot corresponds to them, or that a print can proceed. Compare with independently obtained station telemetry as advisory information only. Mixed colors, unavailable telemetry, unspecified material, and colors that are not six-digit RGB cannot establish a match. A fresh read is needed after project changes.

## Comparing a project with the printer

Choose **Read project filaments**. Each project slot lists all reported physical positions with the same material label and six-digit RGB value. The comparison ignores surrounding spaces and letter case. It does not rank similar colors or choose between identical spools.

A stock printer must report a stable AD5X or Creator 5 station. A Z-Mod printer must report physical positions. Only a confirmed loaded slot with a usable material and color can match. Legacy nozzle labels, unconfirmed sensors and empty positions do not qualify.

**Insufficient data** means the project slot lacks a material or color, or there is no recent usable station reading. **No confirmed exact match** means the reported positions did not establish a match. A missing match does not prove a spool is absent. New printer readings update the comparison. Select **Refresh project filaments** after changing the project.

The physical slot comparison was inspired by [Kiln IFS Tool Map](https://github.com/kilnos-labs/kiln-orca) by kilnos-labs. This panel only reports observations.

## Host data

The pinned [OrcaSlicer host binding](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/plugin/host/PluginHostPresets.cpp) describes `preset_bundle().full_config_value()` as the serialized merged configuration used for slicing, in slot order, and describes string-list serialization. Each call rebuilds that configuration. Older builds may lack this binding; the helper reports unavailable. Tests use mock host responses; no Orca runtime or printer has been verified.
