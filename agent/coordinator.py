class AgentCoordinator:

    def __init__(self, planner, executor):
        self.planner = planner
        self.executor = executor

    def handle_request(self, user_request):

        try:
            # Generate and validate the plan.
            plan = self.planner.create_plan(user_request)

            # Execute the plan.
            execution = self.executor.execute_plan(plan)

            status = execution.get("status", "failed")

            return {
                "success": status == "completed",
                "accepted": status in (
                    "completed",
                    "awaiting_approval"
                ),
                "status": status,
                "goal": plan["goal"],
                "plan": plan,
                "execution": execution
            }

        except Exception as error:

            return {
                "success": False,
                "accepted": False,
                "status": "failed",
                "error": str(error)
            }

    def approve_action(self, request_id):
        return self.executor.approve_and_resume(request_id)

    def reject_action(self, request_id):
        return self.executor.reject(request_id)
