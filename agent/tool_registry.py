import inspect


class ToolRegistry:

    def __init__(self, skill_manager, permission_manager):
        self.tools = {}
        self.skill_manager = skill_manager
        self.permission_manager = permission_manager

    def register(
        self,
        name,
        function,
        description,
        skill,
        permission="automatic",
        argument_schema=None
    ):

        if name in self.tools:
            return False, f"Tool '{name}' already exists."

        if permission not in self.permission_manager.POLICIES:
            return False, "Invalid permission level."

        if not callable(function):
            return False, "Tool function must be callable."

        schema = argument_schema or {}

        if not isinstance(schema, dict):
            return False, "Argument schema must be a dictionary."

        self.tools[name] = {
            "name": name,
            "function": function,
            "description": description,
            "skill": skill,
            "permission": permission,
            "argument_schema": schema
        }

        return True, f"Tool '{name}' registered."

    def get_tool(self, name):
        return self.tools.get(name)

    def list_tools(self):

        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "skill": tool["skill"],
                "permission": tool["permission"],
                "arguments": tool["argument_schema"]
            }
            for tool in self.tools.values()
        ]

    def validate_arguments(self, tool, arguments):

        if not isinstance(arguments, dict):
            return False, "Arguments must be an object."

        schema = tool["argument_schema"]

        unknown = set(arguments) - set(schema)

        if unknown:
            return False, (
                "Unsupported arguments: "
                + ", ".join(sorted(unknown))
            )

        for name, definition in schema.items():

            required = definition.get("required", False)

            if required and name not in arguments:
                return False, f"Missing required argument: {name}"

            if name not in arguments:
                continue

            expected_type = definition.get("type")

            if expected_type == "string":

                if not isinstance(arguments[name], str):
                    return False, f"Argument '{name}' must be a string."

                if not arguments[name].strip():
                    return False, f"Argument '{name}' cannot be empty."

            elif expected_type == "boolean":

                if not isinstance(arguments[name], bool):
                    return False, f"Argument '{name}' must be a boolean."

            elif expected_type == "number":

                if (
                    not isinstance(arguments[name], (int, float))
                    or isinstance(arguments[name], bool)
                ):
                    return False, f"Argument '{name}' must be a number."

            else:
                return False, (
                    f"Unsupported schema type for argument '{name}'."
                )

        try:
            inspect.signature(tool["function"]).bind(**arguments)
        except TypeError as error:
            return False, f"Invalid tool arguments: {error}"

        return True, "Arguments valid."

    def execute(self, name, *args, approval_id=None, **kwargs):

        tool = self.get_tool(name)

        if not tool:
            return False, f"Tool '{name}' is not registered."

        if not self.skill_manager.is_enabled(tool["skill"]):
            return False, f"Skill '{tool['skill']}' is disabled."

        if args:
            return False, "Positional tool arguments are not supported."

        valid, message = self.validate_arguments(tool, kwargs)

        if not valid:
            return False, message

        permission = tool["permission"]

        if permission == "restricted":
            return False, "This action is restricted."

        if permission == "approval_required":

            if approval_id is None:

                request_id, message = (
                    self.permission_manager.request_approval(
                        name,
                        tool["description"]
                    )
                )

                return False, (
                    f"Approval required. Request ID: {request_id}"
                )

            valid = self.permission_manager.consume_approval(
                approval_id,
                tool_name=name
            )

            if not valid:
                return False, "No valid approval exists for this action."

        elif permission != "automatic":
            return False, "Unknown permission level."

        try:
            result = tool["function"](**kwargs)
            return True, result

        except Exception as error:
            return False, f"Tool execution failed: {error}"
