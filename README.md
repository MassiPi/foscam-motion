# Foscam Motion

A [Home Assistant](https://www.home-assistant.io/) custom integration focused on **motion detection** for Foscam
cameras. It talks to the camera locally through its HTTP CGI API, with no cloud involved.

You configure motion detection in the Foscam VMS or in the camera's web interface. Home Assistant reads that
configuration, turns detection on and off, and receives motion notifications.

## What it does

- **Turns motion detection on and off while preserving its configuration.** It reads every parameter, sends them
  all back changing only `isEnable`, then reads again. Areas, schedules, sensitivity and actions stay as they were.
- **Keeps a fallback copy.** If the camera is disabled and returns all zeros, the last valid configuration stored
  in Home Assistant is used.
- **Receives motion through a webhook.** It writes a Home Assistant URL into the camera and turns a sensor on at each call.
- **Reads and writes the camera's Alarm URL.**
- **Shows the configuration** as human-readable sensors.
- **Manages PTZ presets:** go to, save and delete.
- **Reboots the camera** from a button.
- **Turns P2P access on and off** (`getP2PEnable` / `setP2PEnable`), if the camera supports it.
- **Supports multiple cameras**, with English and Italian translations.

## What it does NOT do

- **It does not configure motion detection:** areas, schedules, sensitivity, intervals, actions, image-based and
  PIR detection are read-only.
- No video stream or snapshots (the official Foscam integration covers video and can be installed alongside).
- No manual PTZ movement (up, down, left, right).
- It does not know which preset the camera is currently on.
- It receives no "motion ended" signal: the sensor turns off on a timer.
- It does not restore the webhook by itself if the Alarm URL is changed elsewhere.

## Requirements

- Home Assistant 2026.3 or later (tested with 2026.10.4).
- A Foscam camera supporting `getDevInfo`, `getMotionDetectConfig`, `setMotionDetectConfig`,
  `getAlarmHttpServer` and `setAlarmHttpServer`. Models that only offer `getMotionDetectConfig1` are not supported.
- Home Assistant must reach the camera, and **the camera must reach Home Assistant** (across subnets too).

Built from the responses of a Foscam MDS4031 (firmware 2.121.2.56) and checked with automated tests against
simulated cameras. Compatibility with other models is not guaranteed.

## Installation

### HACS (custom repository)
1. HACS → ⋮ menu → **Custom repositories**.
2. Add `https://github.com/MassiPI/foscam-motion` with type **Integration**.
3. Download **Foscam Motion** and restart Home Assistant.

### Manual
Copy `custom_components/foscam_motion` into `/config/custom_components/` and restart.

## Configuration

**Settings → Devices & services → Add integration → Foscam Motion**, once per camera.

| Field | Notes |
|---|---|
| IP address | A static IP is recommended |
| Port | The camera's HTTP port (80, or 88 on many models) |
| Username and password | A camera account |
| Home Assistant URL | As seen by the camera, e.g. `http://homeassistant.lan:8123` |

### First run
1. Configure motion detection in the VMS or in the camera's web interface.
2. Press **Link to Home Assistant** (this replaces the current Alarm URL).
3. Turn on **Motion detection** and move in front of the camera.

If the camera has never returned a valid configuration, the first activation uses: email and recording actions
(`linkage=10`), normal sensitivity, trigger interval 10, always active, areas 1016 (rows 1-6) and 1023
(rows 7-10). Check that these suit your view.

## Entities

| Platform | Name | Description |
|---|---|---|
| Switch | Motion detection | Turns detection on and off |
| Switch | P2P access | Remote access through Foscam P2P |
| Binary sensor | Motion detected | Available only while the camera is linked |
| Binary sensor | Webhook linked | The Alarm URL matches the integration's webhook |
| Binary sensor | Image based detection, PIR detection | Read-only |
| Sensor | Motion actions | Sound, email, snapshot, recording |
| Sensor | Sensitivity | Lowest to high |
| Sensor | Trigger interval | Effective seconds (camera value + 5) |
| Sensor | Snapshot interval | Seconds |
| Sensor | Schedule | Daily time ranges in the attributes |
| Sensor | Active area cells | Out of 100, with the grid in the attributes |
| Text | Alarm URL | Read and write |
| Button | Link / Unlink | Manages the webhook |
| Button | Reboot camera | Restarts the camera |
| Select | Preset | PTZ cameras only; always returns to "Select" |

The area grid assumes row 1 is at the top and the first cell is on the left.

## Webhook

- Accepts requests from the local network only (GET and POST), with a random ID per camera.
- **Motion detected** stays on for the effective trigger interval plus 2 seconds; each call restarts the timer.
- **Unlink** writes `http://` to the camera (an empty URL is not accepted) and removes the webhook. It leaves an
  Alarm URL that differs from the integration's one untouched.
- Press **Unlink** before removing the integration.

## Actions

```yaml
action: foscam_motion.save_preset   # or foscam_motion.delete_preset
data:
  device_id: YOUR_DEVICE_ID
  name: entrance
```

## Automation example

```yaml
alias: Outdoor camera motion
triggers:
  - trigger: state
    entity_id: binary_sensor.CAMERA_NAME_motion_detected
    from: "off"
    to: "on"
actions:
  - action: persistent_notification.create
    data:
      message: Motion detected
```

## Troubleshooting

```yaml
logger:
  logs:
    custom_components.foscam_motion: debug
```

The configuration is read every 30 seconds. The debug log contains the webhook URL: remove it before sharing.

| Problem | Check |
|---|---|
| Motion detected is unavailable | Press "Link to Home Assistant" |
| The sensor never triggers | Detection on, schedule and areas not empty, Home Assistant reachable from the camera |
| Camera cannot be reached | IP address, port and credentials |

## Security

Credentials are sent to the camera over unencrypted HTTP: use the integration only on a trusted network,
preferably with a dedicated account.

## Disclaimer

Independent project, not affiliated with or endorsed by Foscam. The Foscam name and logo belong to their owners.

## License

[MIT](LICENSE)
