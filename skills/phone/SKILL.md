# Phone Skill

name: phone
version: 1.0
description: Controls supported Android phone functions.

## Capabilities

- Open Android Settings.
- Open Wi-Fi settings.
- Open websites.
- Launch supported Android applications.

## Tools

### open_settings
Description: Opens Android system settings.
Permission: automatic

### open_wifi_settings
Description: Opens Android Wi-Fi settings.
Permission: automatic

### open_website
Description: Opens a website in the Android browser.
Permission: automatic

## Security

- Only execute registered phone tools.
- Do not execute arbitrary shell commands.
- Do not access unrelated files.
- Require approval for sensitive device operations.
