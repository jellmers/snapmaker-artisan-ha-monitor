# Optional iPhone print notifications

Works with the existing MQTT printer status sensor, whether the monitor runs as a Home Assistant App or on Windows. Nothing sends notifications until you import the blueprint and create an automation. This avoids replacing anyone's existing scripts or packages.

## Install

1. Install the Home Assistant Companion App on the iPhone and allow notifications.
2. In Home Assistant, open Settings > Automations & scenes > Blueprints > Import blueprint. Once the release is published, paste this GitHub URL:
   `https://github.com/jellmers/snapmaker-artisan-ha-monitor/blob/main/homeassistant/blueprints/automation/artisan_print_notifications.yaml`
   For local testing before publication, copy the YAML into `/config/blueprints/automation/snapmaker_artisan/artisan_print_notifications.yaml` and reload automations (or restart HA when appropriate).
3. Create an automation from the blueprint. Select the actual printer status sensor under Printer status sensor.
4. Enter the iPhone's actual `notify.mobile_app_...` action (find it in Developer tools > Actions). Do not select an Android or generic notification service; this blueprint uses iOS-specific push settings.
5. Set a title, desired quiet hours and whether daytime Critical Alerts should override Silent/Focus. If using critical alerts, allow Critical Alerts for Home Assistant in iOS notification settings. Disable an existing printer status automation before enabling this one to avoid duplicate notifications; other automations calling an existing notification script are unaffected.
6. Save. Edit the automation later to change the times or disable it completely.

## Default schedule and behavior

- Every evening from 22:00 until 08:00 on weekday mornings or 09:30 on weekend mornings.
- Times use Home Assistant's local timezone. Friday night ends Saturday at 09:30, Sunday night ends Monday at 08:00. The morning cutoff is exclusive; the evening start is inclusive. Enter an evening start later than both morning cutoffs; overlapping windows otherwise make the whole affected day quiet.
- During quiet hours **all** events use iOS passive delivery with no sound, including paused/stopped messages. These are delivered to Notification Center, subject to the phone's settings; they are not delayed until morning.
- Outside quiet hours start messages are ordinary notifications. By default all daytime notifications are ordinary. If critical override is enabled, paused (80%), stopped (100%), completed (50%) and unconfirmed idle (50%) alerts use Critical Alerts. This setting only applies to this automation.
- The state transition filter avoids a second idle alert immediately after a reported completion/stop, a new-start alert on resume, and alerts from an unavailable/unknown state. If HA misses state transitions (including during an outage) an alert may be missed. Not all Artisan firmware sequences have been verified; there is no guaranteed job identity.

## Test safely

First test the phone's action in Developer tools > Actions with a normal payload. For silent delivery test the same action with `data.push.sound: none` and `data.push.interruption-level: passive`; verify on the locked phone. You can also create a temporary dropdown helper with the printer statuses and use it as the blueprint's test source only if you create a separate template sensor mirroring that helper (the blueprint accepts sensors). Never change your genuine printer status to simulate a job. Test the transition sequence: Idle → Starting → Running → Pausing → Paused → Resuming → Running → Finishing → Completed → Idle. Expect start, pause and completion only. Then test Running → Stopping → Stopped → Idle and Running → Idle. Disable/remove the test automation after testing. Manual "Run actions" is not a state-transition test.

See the [iOS notification documentation](https://companion.home-assistant.io/docs/notifications/notifications-basic/) and [Critical Alerts documentation](https://companion.home-assistant.io/docs/notifications/critical-notifications/). Notifications can fail or be delayed; never treat this as a printer safety or fire alert system.
