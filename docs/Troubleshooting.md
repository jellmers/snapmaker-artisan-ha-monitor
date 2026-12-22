# Troubleshooting
- Offline: verify the reserved printer address, TCP 8888, network and another application isn't competing for the printer session. The monitor may coexist poorly with the touchscreen/other clients on some firmware; stop it if printer operation is affected.
- MQTT rejected: check dedicated account, ACL and configured broker address. Discovery does not need the printer to be connected.
- Entities missing: rerun artisan_discovery.py with the configured credentials; review HA MQTT integration and the broker. Confirm names before importing dashboard.
- No matching Orca metadata: verify generated configuration pair, HA package loaded and enabled, webhook trace, broker topic, monitor idle before submission, and Pending/Bound entries. Never send synthetic metadata during an active print.
- Estimates unknown after reconnect or cancellation: intentional. Wait for next fresh submission.
- Stale subscriptions: monitor logs and diagnostic sensors indicate missing data; don't treat unavailable readings as zero.
- Lighting: automatic lighting defaults off and must be enabled in HA. Verify enclosure compatibility and manual brightness while idle. Retained control messages are ignored. No fan switching is exposed.
- Windows startup: verify scheduled task account matches credential export account and check monitor/logs/artisan.log. For imported archives check local PowerShell policy. Don't expose credentials in log snippets.
