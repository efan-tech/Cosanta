class PermissionManager:
    POLICIES = {
        "automatic": "Can execute without approval.",
        "approval_required": "Requires explicit user approval.",
        "restricted": "Cannot be executed."
    }

    def __init__(self):
        self.pending_approvals = {}
        self.next_request_id = 1

    def check_permission(self, permission):
        if permission not in self.POLICIES:
            return False, "Unknown permission level."

        if permission == "automatic":
            return True, "Automatic execution allowed."

        if permission == "approval_required":
            return False, "User approval required."

        return False, "This action is restricted."

    def request_approval(self, tool_name, description):
        request_id = self.next_request_id
        self.next_request_id += 1

        self.pending_approvals[request_id] = {
            "tool": tool_name,
            "description": description,
            "status": "pending"
        }

        return request_id, "Approval requested."

    def approve(self, request_id):
        request = self.pending_approvals.get(request_id)

        if not request:
            return False, "Approval request not found."

        if request["status"] != "pending":
            return False, "Request is no longer pending."

        request["status"] = "approved"
        return True, "Action approved."

    def reject(self, request_id):
        request = self.pending_approvals.get(request_id)

        if not request:
            return False, "Approval request not found."

        if request["status"] != "pending":
            return False, "Request is no longer pending."

        request["status"] = "rejected"
        return True, "Action rejected."

    def consume_approval(self, request_id, tool_name):
        request = self.pending_approvals.get(request_id)

        if not request:
            return False

        if request["status"] != "approved":
            return False

        if request["tool"] != tool_name:
            return False

        request["status"] = "consumed"
        return True
