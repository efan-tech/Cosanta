from agent.tool_registry import ToolRegistry

from phone_control import (
    open_setting,
    open_website,
    open_app
)


def register_phone_tools(registry: ToolRegistry):

    registry.register(
        name="open_settings",
        function=lambda: open_setting("settings"),
        description="Open Android Settings.",
        skill="phone"
    )

    registry.register(
        name="open_wifi_settings",
        function=lambda: open_setting("wifi settings"),
        description="Open Android Wi-Fi settings.",
        skill="phone"
    )

    registry.register(
        name="open_app",
        function=open_app,
        description="Open an installed Android application.",
        skill="phone",
        argument_schema={
            "app_name": {
                "type": "string",
                "required": True
            }
        }
    )

    registry.register(
        name="open_website",
        function=open_website,
        description="Open a website in the phone browser.",
        skill="phone",
        argument_schema={
            "address": {
                "type": "string",
                "required": True
            }
        }
    )

    return registry
