# Offline validation
- All Python modules compiled.
- Six unittest cases passed: configuration, G-code immutability and native headers, generated webhook pair, fragmented TCP packet decoding, metadata acceptance/duplicate/stale handling with paused/cancelled transitions, and MQTT discovery payload structure/unique IDs.
- Paho client was mocked; no broker or printer contacted.
- HA dashboard parsed as YAML; the actual HA renderer was not used.
- Source-only scan found none of the original LAN addresses or personal machine/device names.
- The private Orca webhook is not included. Local settings and credentials are not included.
- PowerShell installer and task registration not executed in this Linux test environment.
- Live firmware compatibility, full completed-print comparison and Windows reboot behavior require acceptance testing; see Release-checklist.md.

Reproduce from repository root: python -m unittest discover -s tests

## v0.2.0-beta
Nine offline tests passed, including App options validation, private config generation, lighting defaults, shared-source equality, and dashboard/discovery entity matching. Repository, app configuration, translations and dashboard YAML parse. Python compilation passed. Docker and PowerShell were unavailable in the test environment; App build, live MQTT discovery, printer connection, dashboard UI and Windows installer remain unverified.

## v0.2.1-beta
16 offline tests passed, including mocked Supervisor discovery, simulated dashboard WebSocket requests, exact MQTT registry mapping (including renamed IDs), collision protection and manual fallback. App schema/translations/dashboard YAML parsed. The previous v0.2.0 was installed on HA OS and received live Artisan telemetry. The new container, MQTT service discovery and dashboard creation are not yet verified in a live HA environment.

## v0.2.2-beta
24 offline unit tests passed (16 existing and eight notification tests). New tests parse the blueprint YAML with a local !input constructor, exercise the actual Jinja templates for quiet-hour boundaries and custom cutoffs, validate the iOS payload branches and notification service guard, and check event sequences including pause/resume and terminal-to-idle suppression. Additional tests cover optional master notification helpers, activity state reconciliation including loss of telemetry, and each per-event switch. Python compilation passed. Reproduce with `python -m unittest discover -s tests -v` in an environment with PyYAML and Jinja2 installed. This is not a Home Assistant schema validation, actual automation execution, iPhone push test or live App upgrade. These still need acceptance testing.
