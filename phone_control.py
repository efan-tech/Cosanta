import subprocess
import re
from urllib.parse import urlparse


# Applications Jarvis is allowed to open
APP_PACKAGES = {
    "youtube": "com.google.android.youtube",
    "whatsapp": "com.whatsapp",
    "chrome": "com.android.chrome",
    "browser": "com.android.chrome",
    "gmail": "com.google.android.gm",
    "google maps": "com.google.android.apps.maps",
    "maps": "com.google.android.apps.maps",
    "camera": "com.android.camera",
}

# Android settings screens
SETTINGS = {
    "settings": "android.settings.SETTINGS",
    "phone settings": "android.settings.SETTINGS",
    "wifi": "android.settings.WIFI_SETTINGS",
    "wi-fi": "android.settings.WIFI_SETTINGS",
    "wifi settings": "android.settings.WIFI_SETTINGS",
    "wi-fi settings": "android.settings.WIFI_SETTINGS",
    "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
    "bluetooth settings": "android.settings.BLUETOOTH_SETTINGS",
    "display": "android.settings.DISPLAY_SETTINGS",
    "display settings": "android.settings.DISPLAY_SETTINGS",
    "sound": "android.settings.SOUND_SETTINGS",
    "sound settings": "android.settings.SOUND_SETTINGS",
    "battery": "android.settings.BATTERY_SAVER_SETTINGS",
    "battery settings": "android.settings.BATTERY_SAVER_SETTINGS",
    "location": "android.settings.LOCATION_SOURCE_SETTINGS",
    "location settings": "android.settings.LOCATION_SOURCE_SETTINGS",
}


def run_command(command):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=15
        )

        return result.returncode == 0

    except (subprocess.TimeoutExpired, OSError):
        return False


def open_app(app_name):
    app_name = app_name.lower().strip()

    package = APP_PACKAGES.get(app_name)

    if not package:
        return f"I don't currently know how to open {app_name}."

    # Check whether the application exists
    installed = run_command([
        "pm", "path", package
    ])

    if not installed:
        return f"I couldn't find {app_name} on your phone."

    success = run_command([
        "monkey",
        "-p",
        package,
        "1"
    ])

    if success:
        return f"Opening {app_name}."

    return f"I couldn't open {app_name}."


def open_setting(setting_name):
    setting_name = setting_name.lower().strip()

    action = SETTINGS.get(setting_name)

    if not action:
        return f"I don't currently support {setting_name} settings."

    success = run_command([
        "am",
        "start",
        "-a",
        action
    ])

    if success:
    
        if setting_name == "settings":
            return "Opening Android Settings."
    
        display_name = setting_name.replace(
            "wi-fi", "Wi-Fi"
        ).replace(
            "wifi", "Wi-Fi"
        )
    
        if display_name.lower().endswith(" settings"):
            display_name = display_name[:-9]
    
        return f"Opening {display_name} settings."

    return f"I couldn't open {setting_name} settings."


def open_website(address):
    address = address.strip()

    if not re.match(r"^https?://", address, re.IGNORECASE):
        address = "https://" + address

    parsed = urlparse(address)

    if not parsed.hostname or "." not in parsed.hostname:
        return "That doesn't appear to be a valid website address."

    success = run_command([
        "am",
        "start",
        "-a",
        "android.intent.action.VIEW",
        "-d",
        address
    ])

    if success:
        return f"Opening {parsed.hostname}."

    return "I couldn't open that website."


def handle_phone_command(text):
    text = text.lower().strip()

    # Open a website
    website_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:open|visit|go to)\s+"
        r"(?:the website\s+)?"
        r"((?:https?://)?[a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?)$",
        text
    )

    if website_match:
        return open_website(website_match.group(1))

    # Open Android settings
    setting_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:open|show)\s+"
        r"(.+?)(?:\s+menu)?$",
        text
    )

    if setting_match:
        target = setting_match.group(1).strip()

        if target in SETTINGS:
            return open_setting(target)

    # Open an application
    app_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:open|launch|start)\s+"
        r"(.+?)$",
        text
    )

    if app_match:
        target = app_match.group(1).strip()

        if target in APP_PACKAGES:
            return open_app(target)

    return None
