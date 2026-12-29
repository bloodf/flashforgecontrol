# Spool details from Spooler

Flashforge Control can show which Spoolman spool sits in each station slot when [Spooler](https://github.com/bloodf/spooler) runs in the same OrcaSlicer. The dashboard shows the spool number, name and grams left beside the physical slot. The Device tab can also report the Spooler preset of that spool to OrcaSlicer's filament sync. Everything here is read only.

This was tested with simulated printers and a fake Spoolman against Spooler v0.48.4 and v0.48.5. It has not been tested on a physical Flashforge printer.

## Without Spooler

Flashforge Control works the same as before. The Materials card shows the printer's report and a short note that spool details are unavailable. The Device tab keeps the generic Orca filament profiles. Nothing else is needed or installed.

## Link a spool to a slot

Set the spool's **Location** in Spoolman to exactly `<printer name> A<n>`:

- `<printer name>` is the name you gave the printer in Flashforge Control. Letter case and repeated spaces are ignored.
- `<n>` is the physical slot number the printer reports, from 1 to 16. The AD5X IFS and Creator 5 stations use 1–4. Z-Mod reports up to 16. Numbers are never shifted or renumbered: `A1` is slot 1. `A0`, `A01` and `A17` match nothing.

Example: a printer named `Bench` with spool 7 at `Bench A2` shows `Spool #7`, `Matte Red` and `640 g` beside slot 2. The Materials card labels AD5X IFS and Z-Mod slots with the same letter (`A1`, `A2`…), so `A2` is the position and `#7` is the Spoolman spool ID. The Creator 5 material station keeps its slot numbers (`#1`–`#4`).

**Use a unique name for each physical printer across all windows, plugins and Spoolman.** The mesh only sees the current process. Spooler uses the same `<name> A<n>` form for Bambu trays. If a Bambu printer, another plugin's printer or another Flashforge printer uses the same name, a spool could appear on the wrong machine. Flashforge Control refuses names it can see are shared: its own saved printers and the printers that U1 Control, Kobra Control or other companions publish. It cannot see the printers saved only in Spooler, so you have to keep those names different.

Flashforge Control never writes a location, never links a spool and never books filament use. Change locations in Spoolman or in Spooler.

### With Spooler's Assign spool

Spooler v0.48.4 can write the location from its own Flashforge card. It needs Spoolman as Spooler's source and Spooler's own **Live Link** to this printer. That link is Spooler's connection over the Flashforge LAN API, separate from Flashforge Control's, and it does not use Moonraker.

1. In Spooler's **Printer** tab (**Impressora**), choose **Add printer** (**Adicionar impressora**). Rename the card with its pencil button to exactly this printer's name in Flashforge Control, at most 40 characters. Spooler writes the card name, so a different name gives a location Flashforge Control does not read. Renaming the card later does not move existing links.
2. Open **Live Link**, set **Printer type** (**Tipo de impressora**) to `Flashforge`, fill **IP address**, **Serial number** and **Check code**, then **Save** (**Salvar**). Spooler's help says the check code is shown with the printer's LAN-only mode on. Keep the Printer tab open until the card shows the live IFS slots. Without this link, Spooler refuses the assignment.
3. On a slot, choose **Assign spool** (**Atribuir bobina**) and pick the spool. Spooler stores `<card name> A<n>` and removes that location from the spool that had it before. **Change spool** (**Trocar bobina**) swaps it.
4. To undo, choose **Unassign** (**Desvincular**) on the slot and confirm **Unassign this spool?** (**Desvincular esta bobina?**). The spool's location becomes empty.

Flashforge Control shows the change on its next refresh after Spooler reads Spoolman again. Typing the location by hand in Spoolman, or with Spooler's **Move** (**Mover**), still works the same way.

## When no spool is shown

A slot shows no spool, and the Device tab keeps the generic profile, when any of these apply:

| Case | English | Português (Brasil) |
|---|---|---|
| Two spools at one location, or one spool listed twice | More than one spool has this location | Mais de uma bobina tem esta localização |
| The location is also another printer's name | This location is also another printer's name | Esta localização também é o nome de outra impressora |
| The station is loading, unloading or reports an unknown state | Station readings held | Leituras da estação retidas |
| The printer doesn't report that position, or Z-Mod's slot data is invalid (for example a `color_limit` outside 1–16) | The printer doesn't report this position | A impressora não informa esta posição |
| The slot is empty or its sensor is unconfirmed | Slot not reported as loaded | Posição não informada como carregada |
| Missing name, grams, material or color, or a multicolor spool | Spool or slot details missing | Faltam dados da bobina ou da posição |
| The spool's material differs from the printer's report | Material differs from the printer | Material diferente do informado pela impressora |
| The spool's color is far from the printer's report (CIEDE2000 above 15) | Color differs from the printer | Cor diferente da informada pela impressora |

The color check only rejects. Color is never used to choose a spool.

**Check similar spools by hand.** The printer reports only a material name and a color for each slot, with no RFID or spool ID. If you swap two spools of the same material and similar color (within CIEDE2000 15, for example two PLA reds), nothing in the report changes, so each still shows at its old location and the Device tab proposes the preset for the spool that used to be there. After moving spools, update their Spoolman locations and check them at the printer before slicing.

The whole card shows no spools in these cases:

| Case | English | Português (Brasil) |
|---|---|---|
| Spooler is not loaded in this OrcaSlicer | Spooler isn't running in this OrcaSlicer. Spool details are unavailable. | O Spooler não está em execução neste OrcaSlicer. Os dados das bobinas estão indisponíveis. |
| Spooler has not read Spoolman yet | Waiting for Spooler to read Spoolman. Open Spooler to refresh its stock. | Aguardando o Spooler ler o Spoolman. Abra o Spooler para atualizar o estoque. |
| The stock is older than 120 seconds | Spooler's stock is more than 2 minutes old. Open Spooler to refresh it. No spool is shown meanwhile. | O estoque do Spooler tem mais de 2 minutos. Abra o Spooler para atualizá-lo. Nenhuma bobina é exibida até lá. |
| Spooler is older than 0.39.17 or uses a newer format | This Spooler version doesn't share its stock. Update Spooler. | Esta versão do Spooler não compartilha o estoque. Atualize o Spooler. |
| Spooler's source is not Spoolman | Spooler's spool source isn't Spoolman, so no spool is shown. | A origem das bobinas no Spooler não é o Spoolman, então nenhuma bobina é exibida. |
| The published Spoolman address is invalid or contains credentials | Spooler's Spoolman address can't be verified, so no spool is shown. | Não foi possível verificar o endereço do Spoolman no Spooler, então nenhuma bobina é exibida. |
| Spooler reports a Spoolman error | Spooler couldn't read Spoolman, so no spool is shown. | O Spooler não conseguiu ler o Spoolman, então nenhuma bobina é exibida. |
| The stock has an invalid shape | Spooler's stock couldn't be read, so no spool is shown. | Não foi possível ler o estoque do Spooler, então nenhuma bobina é exibida. |
| Spooler's session, source generation or stock changed during the reading | Spooler's stock changed during the reading. The next reading updates it. | O estoque do Spooler mudou durante a leitura. A próxima leitura o atualiza. |
| Another destination uses this printer name | Another printer uses this name. Give each printer a unique name in Spoolman to see its spools. | Outra impressora usa este nome. Dê um nome único a cada impressora no Spoolman para ver as bobinas. |

Each printer refresh reads the stock again, so an edited, moved or removed spool updates on the next refresh. Flashforge Control does not ask Spooler to read Spoolman. If the stock is out of date, open Spooler's tab, which refreshes it.

## Device tab profiles

When a slot shows a spool, the Device agent can report a Spooler preset as the tray's `tray_info_idx`. OrcaSlicer's **Synchronize filament list from AMS** then proposes that preset. This needs all of the following:

1. The selected printer preset uses **Flashforge Control LAN**, points at this printer's address and matches the reported model. For Moonraker, the preset must name a supported Flashforge model.
2. The first nozzle diameter matches the system printer preset at the root of the inheritance chain. For example, a copy of a 0.4 mm preset edited to 0.6 mm keeps generic profiles even if OrcaSlicer accepts the inherited filaments. An unsaved edit to the system preset itself can go undetected when OrcaSlicer exposes only the edited values.
3. Spooler's `<OrcaSlicer data folder>/spooler/profiles.json` is version 1, a regular file of at most 2 MiB, written during the current Spooler session. It lists exactly one preset for the label `<model> <nozzle>`. The worker matches the current Spoolman filament number to a preset and takes its Orca filament ID from the file.
4. On hosts with a UI queue (`set_queue_on_main_fn`), the agent rechecks the active printer, system root and nozzle on the UI thread immediately before delivering the status. It looks up each candidate by name in OrcaSlicer's filament collection. The preset must be compatible, have no parent and name only the active system root in `compatible_printers`. This distinguishes roots such as HS and HF with the same model and nozzle. If the host exposes `filament_id` through `config_value`, it must match the file. Otherwise the ID comes from Spooler's map alone.

With **presets per spool**, Spooler v0.48.5 lists each spool's preset in `spools`. Its `filaments` entry for the same printer names only the lowest-numbered spool of that filament. Flashforge Control accepts that direct match when unique. For another spool of the same filament, it checks the preset ID that Spooler derives from the current filament number, system printer name and spool number. If the system name is unavailable or Spooler changes that ID format, an indirect match stays generic. The agent never substitutes another spool's preset. Shared filament presets still work without a per-spool entry.

Spooler can publish a change of filament in stock before replacing the map. While the map cannot confirm that spool's new filament, even fresh status updates keep the slot generic. The next refresh after the map catches up restores the link automatically.

A missing or incompatible preset leaves only that slot generic. The Materials card can still show its spool. If the UI cannot read the collection or identify the system root, all slots keep generic profiles.

Before delivering a queued status, the agent checks the slot against Spooler's current in-memory stock. A different spool or filament at A2, for example, leaves A2 generic until the next refresh. Other confirmed slots keep their IDs. An expired stock reading or a change of Spooler session or source generation invalidates all pending links.

Spooler v0.48.5 replaces `profiles.json` when its map changes. The worker reads the contents. The UI checks only the file metadata, including file identity, size and timestamps. A missing or changed file invalidates the entire queued map, even if the preset names stayed the same. The next refresh reads the new map without a reconnect or `pushall`. This check cannot detect a rewrite that preserves all observed metadata or a change made after the final check.

The agent also queues one printer preset read at a time to detect changes at the same address without a new connection or `pushall`. A delayed status can show generic profiles while the next refresh picks up the new nozzle. Reconnecting or unloading discards pending callbacks. On hosts without a UI queue the agent keeps generic filament profiles, including after a nozzle change or preset removal. It never queries the host collection from the network worker.

Spooler names a printer by its model alone when it knows only one preset of that model. That label does not identify the nozzle, so it is not accepted. In that case, and in every other case without this proof, the tray keeps the generic Orca filament profile it had before. Always review the proposed presets before slicing.

The session check compares the file's `updated` with the `started` time of Spooler's entry in the plugin mesh, in whole seconds, because Spooler writes `updated` as whole seconds. A file written in the same second the session started counts. A missing, unreadable or malformed file, a missing or non-numeric `updated`, or a session without a start time keeps the generic profile. A file from an earlier session also keeps the generic profile, because it may name presets that no longer exist. After OrcaSlicer starts, Spooler v0.48.4 writes the file once it builds its presets from Spoolman, and the next status update uses it. If Spooler is reloaded without restarting OrcaSlicer and its presets did not change, it may not write the file again. The tray then keeps the generic profile until Spooler writes the file or OrcaSlicer restarts.

No other Spooler file is read. In particular, `spooler_settings.json`, `keep_slots.json` and `matches.json` are not opened.

## What Flashforge Control does not do

- The page and agent share one local mesh entry. It publishes saved printer names only, updates on changes and leaves when the last user unloads. It sends no mailbox requests and writes no presence files.
- It does not write to Spoolman, Spooler's files, the project, presets, G-code or the printer.
- It does not link spools automatically, book usage or change **Keep Slots Synced**.
- It opens no extra network connection and asks for no extra permission. The stock comes from memory, and `profiles.json` comes from OrcaSlicer's data folder.
- It sends only the spools at this printer's locations to the dashboard. It never sends the Spoolman address, Spooler errors or the rest of the stock, and it logs none of them.

## Station operation codes

When the AD5X IFS or Creator 5 station reports an operation, the Materials card shows the raw `stateAction`, `stateStep` and loading slot. Only the AD5X actions documented in the [Parallel-7 AD5X 1.2.1 reference](https://github.com/Parallel-7/flashforge-api-docs/blob/7e3bc8b8d196f0bab25205cf0fde2c99c010798b/endpoints/endpoints_ad5x_1.2.1.yaml#L647-L656) get a name: 0 Idle, 1 Loading, 2 Unloading, 3 Canceling. The Creator 5 reference documents no meanings. The Creator 5 Pro reports 4 and 5 during normal printing and completion, so those codes show as "No documented meaning" and are not treated as calibration. A missing or invalid value shows as "not reported". While the station reports an operation, its slots are held: the Device tab sends no station slots and no spool is shown.

This display was adapted from `_station_stage_text` in [copersdann/flashforge-ifs-orca](https://github.com/copersdann/flashforge-ifs-orca/blob/28ff3c02659e0c79a8c4f4374df231e8faf9e13f/plugin/flashforge_ifs.py#L214-L224) (MIT, © 2026 copersdann). See [NOTICE](../NOTICE.md).
