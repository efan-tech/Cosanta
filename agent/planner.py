import json
import re


class AgentPlanner:

    def __init__(self, llm, skill_manager, tool_registry):

        self.llm = llm
        self.skill_manager = skill_manager
        self.tool_registry = tool_registry

    def get_available_tools(self):

        available = []

        for tool in self.tool_registry.list_tools():

            if self.skill_manager.is_enabled(tool["skill"]):
                available.append(tool)

        return available

    def build_prompt(self, user_request):

        tools = self.get_available_tools()

        return [
            {
                "role": "system",
                "content": """
You are Jarvis, an AI agent planner.

Convert user requests into structured action plans.

SECURITY RULES:

1. Only use tools in the available tools list.
2. Never invent tools.
3. Never invent arguments.
4. Follow each tool's argument schema exactly.
5. Never generate Python code or shell commands.
6. Break complex requests into ordered steps.
7. Use {} when a tool requires no arguments.
8. If no available tool can perform the request,
   return an empty steps list.
9. Never execute tools yourself.
10. Return valid JSON only.

Use this exact structure:

{
    "goal": "Description of the user's goal",
    "steps": [
        {
            "tool": "registered_tool_name",
            "arguments": {}
        }
    ],
    "requires_approval": false,
    "explanation": "Brief explanation"
}

The server independently validates all generated plans.
"""
            },
            {
                "role": "user",
                "content": (
                    f"Available tools:\n"
                    f"{json.dumps(tools, indent=2)}\n\n"
                    f"User request: {user_request}"
                )
            }
        ]

    def parse_response(self, response):

        try:
            return json.loads(response)

        except json.JSONDecodeError:
            pass

        match = re.search(
            r"\{.*\}",
            response,
            re.DOTALL
        )

        if not match:
            raise ValueError("The AI did not return valid JSON.")

        try:
            return json.loads(match.group())

        except json.JSONDecodeError as error:
            raise ValueError("Could not parse the AI plan.") from error

    def validate_plan(self, plan):

        if not isinstance(plan, dict):
            raise ValueError("Plan must be a JSON object.")

        if not isinstance(plan.get("goal"), str):
            raise ValueError("Plan is missing a valid goal.")

        steps = plan.get("steps")

        if not isinstance(steps, list):
            raise ValueError("Plan steps must be a list.")

        if len(steps) > 10:
            raise ValueError("Plan exceeds the maximum of 10 steps.")

        available_tools = {
            tool["name"]: tool
            for tool in self.get_available_tools()
        }

        validated_steps = []
        requires_approval = False

        for step in steps:

            if not isinstance(step, dict):
                raise ValueError("Invalid step format.")

            tool_name = step.get("tool")
            arguments = step.get("arguments", {})

            if tool_name not in available_tools:
                raise ValueError(
                    f"Unauthorized or unavailable tool: {tool_name}"
                )

            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be an object.")

            tool = self.tool_registry.get_tool(tool_name)

            valid, message = self.tool_registry.validate_arguments(
                tool,
                arguments
            )

            if not valid:
                raise ValueError(
                    f"Invalid arguments for {tool_name}: {message}"
                )

            if tool["permission"] == "restricted":
                raise ValueError(
                    f"Restricted tool requested: {tool_name}"
                )

            if tool["permission"] == "approval_required":
                requires_approval = True

            validated_steps.append({
                "tool": tool_name,
                "arguments": arguments
            })

        return {
            "goal": plan["goal"],
            "steps": validated_steps,
            "requires_approval": requires_approval,
            "explanation": str(
                plan.get("explanation", "Plan generated.")
            )
        }

    def create_plan(self, user_request):

        if not isinstance(user_request, str):
            raise ValueError("User request must be text.")

        if not user_request.strip():
            raise ValueError("User request cannot be empty.")

        messages = self.build_prompt(user_request)

        response = self.llm.generate(messages)

        plan = self.parse_response(response)

        return self.validate_plan(plan)
