# OrcaSlicer integration (optional)

On the computer running OrcaSlicer, copy the orcaslicer folder to a permanent local directory. Run:
```sh
python3 configure.py --ha-url http://homeassistant.local:8123
```
Use your actual local HA origin. On Windows substitute python for python3 as appropriate. If you customised the monitor base_topic use --topic with the same value. The generator creates a private matching pair: orca_config.json and artisan_orca_metadata.yaml. Do not share them or commit them. Keep the JSON beside artisan_metadata.py.

Copy the generated YAML into HA /config/packages/. If packages are not enabled, merge the following into the existing homeassistant configuration (do not create a duplicate homeassistant key):
```yaml
homeassistant:
  packages: !include_dir_named packages
```
Check HA configuration, restart HA when appropriate and confirm the automation “Artisan - Orca print metadata relay” exists.

In the Artisan-specific Orca process preset, add the post-processing command (adjust absolute paths; retain quotes):
```text
"/absolute/path/to/python3" "/absolute/path/to/orcaslicer/artisan_metadata.py"
```
Orca appends the G-code filepath. Windows users substitute their python.exe and script paths. Keep other compatible post-processing scripts if necessary; order matters if they modify G-code. Use the metadata script last. Only use the Artisan preset. The script skips ordinary exports and only handles OctoPrint network uploads.

### Keep the command across projects

Save the edited process as a named **user process preset** for your Artisan using the save icon beside the process preset name. Make sure that preset is selected when starting a new project. Older 3MF projects can restore their own process settings; after opening one or updating OrcaSlicer, verify the post-processing field still contains the command and select/reapply your saved preset if needed. Reslice before sending a newly changed project. Do not accidentally add the command twice. Existing users with a working webhook pair should keep it rather than regenerate it.

### OrcaSlicer plugin status

The native plugin path is experimental, not a supported replacement yet. Tests have observed export and upload events and extracted an estimated time from a temporary G-code file, but the upload event exposed only a temporary name, not enough to reliably associate the real filename, destination and job; cached reprints may not emit a new export event. See [OrcaSlicer issue #18858](https://github.com/OrcaSlicer/OrcaSlicer/issues/18858). Keep using the proven post-processing setup for now.

Start the monitor and verify Idle before sending and starting a print directly from Orca. The script does not modify the print file. It logs to orca_metadata.log beside the script; HTTP 200 is only webhook receipt, not proof of a matched job. Monitor logs should show Pending and Bound; verify HA relay trace and sensors.

The printer does not provide a verified job identity through the observed interface. Metadata is associated with the next active job within ten minutes of capture. Do not start a different print in that interval after a failed upload. A restart, reconnect or unmatched job clears the estimate; estimates are not reconstructed mid-print. Progress uses physical G-code lines or native header counts, not an independently verified percent. Time estimates can differ from actual print time. The slicer script fails open: metadata errors do not block ordinary printing.
