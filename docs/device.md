# Flashforge Control in OrcaSlicer

## Connect a saved printer

The plugin page works without changing how OrcaSlicer sends prints. For the native **Device** tab, use a build with the [printer agent API](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/plugin/pluginTypes/printerAgent/PrinterAgentPluginCapability.cpp#L180-L222). These directions follow the OrcaSlicer 2.5.4 source. Verify the controls in your build before sending anything.

1. Enable the plugin and add the printer on its page. Verify the name, address and live status on a trusted LAN.
2. In **Preferences** under **Developer** and **Experimental Features**, find **Use printer agents instead of print hosts**. This [global preference](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/slic3r/GUI/Preferences.cpp#L2365-L2375) is [off by default](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/libslic3r/AppConfig.cpp#L724-L728). Enable it only if you want to route jobs for non-Bambu printers through agents. It also affects your other printers. Leave it off to keep classic print-host uploads. The [development build](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/GUI/Operations/PreferenceOps.cpp#L618-L626) uses the same option.
3. Edit a copy of a compatible printer preset in Advanced mode. In **Basic information**, find the **Advanced** section and open [**Printer Agent**](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/slic3r/GUI/Tab.cpp#L5559-L5582). Under [**Plugins**](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/slic3r/GUI/Field.cpp#L2103-L2126), choose **Flashforge Control LAN**. Save the copy. This sets `printer_agent` to `flashforgecontrol`. If the preset already has a `print_host`, check that its address and port match the saved printer.
4. Select the printer in [**Device**](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/slic3r/GUI/MainFrame.cpp#L1687-L1722). **Device (Web)** opens the printer's web interface. The plugin page and the [device picker](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/GUI/DeviceCore/DevManager.cpp#L728-L857) keep separate selections. Verify both before acting. The plugin announces only saved printers. Manual connection by address requires one matching saved endpoint and a successful read.
5. Check the job state, progress and temperatures against the machine. The plugin page contains camera snapshots, file browsing, [project filament comparison](project.md) and confirmed pause, resume and cancel. Those controls are disabled by default.

If the agent is missing, check that the plugin and its printer connection are enabled, then reopen the printer settings. If your build lacks this option, use the plugin page. To undo the test, select the original preset and restore the previous global preference. The plugin never edits either setting.

Adding a saved address connects over the LAN. Account pairing, unpairing and certificate validation are unavailable. The agent reports these operations as unsupported and keeps the saved printer unchanged.

## Filament sync

1. Wait for current readings from the AD5X IFS or the Creator 5 series material station. Check that the saved printer in **Device** matches the machine at your bench. Use the dashboard for a [read-only comparison](project.md) with the current project.
2. To change project filaments, use OrcaSlicer’s [**Synchronize filament list from AMS**](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/GUI/Plater.cpp#L3946-L3953) control if available. That [tooltip](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/slic3r/GUI/Plater.cpp#L3370) also applies to other supported material systems. Review the physical positions, colors and proposed profiles before slicing. The four positions follow station slots 1–4, regardless of the active tool.
3. Verify any gaps against the machine. A blank position may mean missing data. OrcaSlicer can preserve project settings or [substitute Generic PLA in mapping mode](https://github.com/OrcaSlicer/OrcaSlicer/blob/74449c731fb5ebcbb13dd950aa2016feef83a76c/src/libslic3r/PresetBundle.cpp#L4810-L4833) when a profile is missing. Never use that substitution as evidence of a loaded spool. Cancel or correct a mismatch.

The printer agent uses OrcaSlicer’s [subscription mode](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/plugin/pluginTypes/printerAgent/PrinterAgentPluginCapability.cpp#L25-L32). It sends positions, colors and occupancy in the [status message](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/Utils/MoonrakerPrinterAgent.cpp#L687-L805). The host [reads the slot addresses](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/GUI/DeviceCore/DevFilaSystem.cpp#L947-L984) and [builds the filament list](https://github.com/OrcaSlicer/OrcaSlicer/blob/ba137e1af129c2656effad2d6590147526a517e1/src/slic3r/GUI/Plater.cpp#L6261-L6335). A loaded spool can have a color and no preset. Preset IDs come from the [Orca filament library](https://github.com/OrcaSlicer/OrcaSlicer/tree/ba137e1af129c2656effad2d6590147526a517e1/resources/profiles/OrcaFilamentLibrary/filament). No temperatures, remaining weight or spool identity are inferred.

The plugin never applies presets, assigns project filaments to hardware or writes to the printer’s material station. See the [supported reports and limits](compatibility.md#filament-slots).

## Transfer and controls

This adapter handles the host's read-only status and version requests. It does not upload, start, clear a build plate or retry a command. Public implementations use different 3MF and G-code paths. Verify the model, firmware, file collision behavior and material mapping before adding a transfer. [Firmware evidence](compatibility.md) lists the supported telemetry and its limits.

## Related OrcaSlicer projects

[U1 Control](https://github.com/bloodf/u1control) and [Kobra Control](https://github.com/bloodf/kobracontrol) informed the separate Page and Device capabilities, printer selection and command checks. [Orca UI Foundation](https://github.com/bloodf/orca-ui-foundation/tree/v6.1.1) supplies the shared interface. [Spooler](https://github.com/bloodf/spooler/issues/236) supplied examples of station data. The following projects informed the workflow review. Hardware results reported by their authors apply to their own implementations.

| Reference | Workflow examined | Scope in Flashforge Control |
|---|---|---|
| [ben0551/orca-flashforge-c5](https://github.com/ben0551/orca-flashforge-c5/tree/50107713d616d25c9768587c9e95a8cead5059a6) | Creator 5 Device tab, files, Send and Print | Device telemetry and read-only stored files. Transfer and remote start need separate verification. |
| [UshMask/flashforge-device-tab](https://github.com/UshMask/flashforge-device-tab/tree/f86bb181d177af09fb2d3a0f7c7b17a7edb208dc) | Printer setup, camera and monitoring | Saved private IPv4 endpoints and optional JPEG frames. No network scan. |
| [LMcSeam/flashforge-creator5-orca-plugin](https://github.com/LMcSeam/flashforge-creator5-orca-plugin/tree/bfda6e1123df32f5c1d6599c27f008741bdceb44) | Stock Creator series and alternate Z-Mod or Open Creator firmware | Stock HTTP API on port 8898. No alternate firmware adapter. |
| [monkyja/flashforge-connect](https://github.com/monkyja/flashforge-connect/tree/88d9238baff1da122ee7983ad650f9955f55199a) | Flashforge account and printer association | Saved local connections without account login. |
| [copersdann/flashforge-ifs-orca](https://github.com/copersdann/flashforge-ifs-orca/tree/28ff3c02659e0c79a8c4f4374df231e8faf9e13f) | AD5X IFS and project slot assignment | Compare reported slots with project materials and colors. No automatic mapping or slot writes. |
| [heberdiafet/flashforge-monitor](https://github.com/heberdiafet/flashforge-monitor/tree/30e5d24a3a3da01d2aef62937f5d0a14e1d100a0) | AD5X and 5M monitoring, files and machine control | Job and temperature history, file list and confirmed job controls. No jogging, heating or calibration. |

The automated checks use simulated devices. Complete the [operator checklist](release.md) on a compatible OrcaSlicer build and printer before relying on these workflows.
