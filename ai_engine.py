"""
Enhanced AI engine with agent capabilities for onboarding/offboarding.
"""

from langchain.llms import OpenAI
from langchain.agents import Tool, initialize_agent, AgentType
from profile_validator import ProfileValidator
from onboarding_agent import OnboardingAgent
from offboarding_agent import OffboardingAgent
from approval_workflow import ApprovalWorkflow
from access_checker import AccessChecker


class DevOpsAIEngine:
    def __init__(self):
        self.validator = ProfileValidator()
        self.onboarding_agent = OnboardingAgent()
        self.offboarding_agent = OffboardingAgent()
        self.approval_workflow = ApprovalWorkflow()
        self.access_checker = AccessChecker()
        
        self.tools = [
            Tool(
                name="ValidateUserProfile",
                func=self._validate_profile,
                description="Validates a user's profile across LDAP, Crowd, regions, and project entitlements. Input: user_id,project_id"
            ),
            Tool(
                name="CreateOnboardingPlan",
                func=self._create_onboarding,
                description="Creates an onboarding plan for a new user. Input: user_id,project_id,manager_email"
            ),
            Tool(
                name="ExecuteOnboarding",
                func=self._execute_onboarding,
                description="Executes an onboarding plan (requires prior plan creation). Input: user_id,project_id,manager_email"
            ),
            Tool(
                name="CreateOffboardingPlan",
                func=self._create_offboarding,
                description="Creates an offboarding plan to revoke all access. Input: user_id,manager_email"
            ),
            Tool(
                name="VerifyAccessRevoked",
                func=self._verify_revocation,
                description="Verifies that all access has been revoked for a user. Input: user_id"
            ),
            Tool(
                name="CheckToolAccess",
                func=self._check_access,
                description="Checks if a user has access to a specific tool. Input: user_name,tool_name"
            ),
            Tool(
                name="GetPendingApprovals",
                func=self._get_pending,
                description="Gets pending approval requests for a manager. Input: manager_email"
            )
        ]

    def _validate_profile(self, input_str: str) -> str:
        parts = input_str.split(",")
        user_id = parts[0].strip()
        project_id = parts[1].strip() if len(parts) > 1 else None
        
        result = self.validator.validate_user(user_id, project_id)
        
        output = f"Profile Validation for {user_id}:\n"
        output += f"- LDAP Status: {result.ldap_status}\n"
        output += f"- Region Status: {result.region_status}\n"
        output += f"- Crowd Status: {result.crowd_status}\n"
        
        if result.missing_groups:
            output += f"- Missing Groups: {', '.join(result.missing_groups)}\n"
        if result.missing_dgs:
            output += f"- Missing DGs: {', '.join(result.missing_dgs)}\n"
        if result.errors:
            output += f"- Errors: {'; '.join(result.errors)}\n"
        if result.recommendations:
            output += f"- Recommendations: {'; '.join(result.recommendations)}\n"
        
        return output

    def _create_onboarding(self, input_str: str) -> str:
        parts = input_str.split(",")
        user_id = parts[0].strip()
        project_id = parts[1].strip()
        manager_email = parts[2].strip() if len(parts) > 2 else "manager@company.com"
        
        plan = self.onboarding_agent.create_onboarding_plan(user_id, project_id, manager_email)
        
        output = f"Onboarding Plan for {user_id} on {project_id}:\n"
        output += f"- Status: {plan.status}\n"
        output += f"- Actions to execute: {len(plan.actions)}\n"
        
        for action in plan.actions:
            approval_note = "(requires manager approval)" if action.requires_approval else "(auto-approved)"
            output += f"  • {action.action_type}: {action.target} {approval_note}\n"
        
        return output

    def _execute_onboarding(self, input_str: str) -> str:
        parts = input_str.split(",")
        user_id = parts[0].strip()
        project_id = parts[1].strip()
        manager_email = parts[2].strip() if len(parts) > 2 else "manager@company.com"
        
        plan = self.onboarding_agent.create_onboarding_plan(user_id, project_id, manager_email)
        results = self.onboarding_agent.execute_plan(plan)
        
        output = f"Onboarding Execution Results for {user_id}:\n"
        output += f"- Executed: {len(results['executed'])} actions\n"
        output += f"- Pending Approval: {len(results['pending_approval'])} actions\n"
        
        if results['pending_approval']:
            output += "\nActions awaiting manager approval:\n"
            for pa in results['pending_approval']:
                output += f"  • {pa['type']}: {pa['target']} (approver: {pa['approver']})\n"
        
        return output

    def _create_offboarding(self, input_str: str) -> str:
        parts = input_str.split(",")
        user_id = parts[0].strip()
        manager_email = parts[1].strip() if len(parts) > 1 else "manager@company.com"
        
        plan = self.offboarding_agent.create_offboarding_plan(user_id, manager_email)
        
        output = f"Offboarding Plan for {user_id}:\n"
        output += f"- Crowd groups to remove: {len(plan['crowd_groups_to_remove'])}\n"
        output += f"- DGs to remove: {len(plan['dgs_to_remove'])}\n"
        output += f"- Approvals required: {len(plan['requires_approval'])}\n"
        
        if plan['requires_approval']:
            output += "\nActions requiring approval:\n"
            for req in plan['requires_approval']:
                output += f"  • {req['type']}: {req['target']} (approver: {req['approver']})\n"
        
        return output

    def _verify_revocation(self, user_id: str) -> str:
        result = self.offboarding_agent.verify_access_revoked(user_id.strip())
        
        if result["fully_revoked"]:
            return f"✓ All access has been successfully revoked for {user_id}."
        else:
            output = f"⚠ Remaining access found for {user_id}:\n"
            for access in result["remaining_access"]:
                output += f"  • {access['type']}: {access.get('name', access.get('status'))}\n"
            return output

    def _check_access(self, input_str: str) -> str:
        parts = input_str.split(",")
        user_name = parts[0].strip()
        tool_name = parts[1].strip() if len(parts) > 1 else ""
        
        return self.access_checker.check_access(user_name, tool_name)

    def _get_pending(self, manager_email: str) -> str:
        pending = self.approval_workflow.get_pending_for_approver(manager_email.strip())
        
        if not pending:
            return f"No pending approvals for {manager_email}"
        
        output = f"Pending approvals for {manager_email}:\n"
        for item in pending:
            output += f"  • [{item['action_id']}] {item['action_type']}: "
            output += f"Add {item['user_id']} to {item['target']}\n"
        
        return output
