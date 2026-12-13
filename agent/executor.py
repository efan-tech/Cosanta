import re
from copy import deepcopy


class AgentExecutor:
    def __init__(self, tool_registry):
        self.tool_registry = tool_registry
        self.pending_executions = {}

    def execute_plan(self, plan):
        if not isinstance(plan, dict):
            return {
                "success": False,
                "status": "failed",
                "error": "Invalid plan."
            }

        steps = plan.get("steps")

        if not isinstance(steps, list):
            return {
                "success": False,
                "status": "failed",
                "error": "Invalid plan steps."
            }

        if len(steps) > 10:
            return {
                "success": False,
                "status": "failed",
                "error": "Plan exceeds maximum of 10 steps."
            }

        for step in steps:
            if not isinstance(step, dict):
                return {
                    "success": False,
                    "status": "failed",
                    "error": "Invalid step format."
                }

            if not isinstance(step.get("tool"), str):
                return {
                    "success": False,
                    "status": "failed",
                    "error": "Invalid tool name."
                }

            if not isinstance(step.get("arguments", {}), dict):
                return {
                    "success": False,
                    "status": "failed",
                    "error": "Invalid tool arguments."
                }

        return self._run_steps(
            plan=deepcopy(plan),
            start_index=0,
            results=[]
        )

    def _run_steps(
        self,
        plan,
        start_index,
        results,
        approval_id=None
    ):
        steps = plan["steps"]

        for index in range(start_index, len(steps)):
            step = steps[index]

            tool_name = step["tool"]
            arguments = step.get("arguments", {})

            success, result = self.tool_registry.execute(
                tool_name,
                approval_id=approval_id,
                **arguments
            )

            # Approval is only used once, for the paused action.
            approval_id = None

            if not success:

                approval_match = re.search(
                    r"Approval required\. Request ID:\s*(\d+)",
                    str(result)
                )

                if approval_match:
                    request_id = int(approval_match.group(1))

                    self.pending_executions[request_id] = {
                        "plan": deepcopy(plan),
                        "next_step": index,
                        "results": deepcopy(results)
                    }

                    return {
                        "success": False,
                        "status": "awaiting_approval",
                        "approval_id": request_id,
                        "pending_action": {
                            "tool": tool_name,
                            "arguments": arguments
                        },
                        "results": results,
                        "message": str(result)
                    }

                results.append({
                    "step": index + 1,
                    "tool": tool_name,
                    "success": False,
                    "result": str(result)
                })

                return {
                    "success": False,
                    "status": "failed",
                    "results": results,
                    "error": f"Execution stopped at step {index + 1}."
                }

            results.append({
                "step": index + 1,
                "tool": tool_name,
                "success": True,
                "result": str(result)
            })

        return {
            "success": True,
            "status": "completed",
            "results": results
        }

    def approve_and_resume(self, request_id):
        pending = self.pending_executions.get(request_id)

        if not pending:
            return {
                "success": False,
                "status": "failed",
                "error": "No pending execution found."
            }

        permission_manager = self.tool_registry.permission_manager

        approved, message = permission_manager.approve(request_id)

        if not approved:
            return {
                "success": False,
                "status": "failed",
                "error": message
            }

        # Remove the old pending execution before resuming.
        del self.pending_executions[request_id]

        return self._run_steps(
            plan=pending["plan"],
            start_index=pending["next_step"],
            results=pending["results"],
            approval_id=request_id
        )

    def reject(self, request_id):
        pending = self.pending_executions.get(request_id)

        if not pending:
            return {
                "success": False,
                "status": "failed",
                "error": "No pending execution found."
            }

        permission_manager = self.tool_registry.permission_manager

        rejected, message = permission_manager.reject(request_id)

        if not rejected:
            return {
                "success": False,
                "status": "failed",
                "error": message
            }

        del self.pending_executions[request_id]

        return {
            "success": True,
            "status": "rejected",
            "results": pending["results"],
            "message": "Execution rejected by the user."
        }
