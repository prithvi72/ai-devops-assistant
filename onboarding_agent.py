"""
Automated onboarding agent that provisions all necessary access for new users.
Operates under guardrails and requires manager approval for sensitive changes.
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from profile_validator import ProfileValidator, ValidationResult
from config import REQUIRE_MANAGER_APPROVAL, GUARDRAILS, AGENT_CONFIG


class ActionStatus(Enum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class OnboardingAction:
    action_id: str
    action_type: str
    user_id: str
    target: str  # group name, DG name, etc.
    status: ActionStatus
    requires_approval: bool
    approver_email: Optional[str] = None
    created_at: str = ""
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class OnboardingPlan:
    user_id: str
    project_id: str
    actions: List[OnboardingAction] = field(default_factory=list)
    validation_result: Optional[ValidationResult] = None
    created_at: str = ""
    status: str = "draft"


class OnboardingAgent:
    def __init__(self, data_path: str = "data/"):
        self.data_path = data_path
        self.validator = ProfileValidator(data_path)
        self._load_data()

    def _load_data(self):
        with open(f"{self.data_path}project_entitlements.json") as f:
            self.project_entitlements = json.load(f)
        with open(f"{self.data_path}distribution_groups.json") as f:
            self.distribution_groups = json.load(f)
        with open(f"{self.data_path}team_contacts.json") as f:
            self.team_contacts = json.load(f)
        try:
            with open(f"{self.data_path}pending_approvals.json") as f:
                self.pending_approvals = json.load(f)
        except FileNotFoundError:
            self.pending_approvals = {"pending": []}

    def create_onboarding_plan(self, user_id: str, project_id: str, 
                                manager_email: str) -> OnboardingPlan:
        """
        Creates a comprehensive onboarding plan based on project entitlements.
        Identifies all missing access and generates actions.
        """
        plan = OnboardingPlan(
            user_id=user_id,
            project_id=project_id,
            created_at=datetime.utcnow().isoformat()
        )

        # Validate current state
        validation = self.validator.validate_user(user_id, project_id)
        plan.validation_result = validation

        project = self.project_entitlements.get("projects", {}).get(project_id)
        if not project:
            plan.status = "error"
            return plan

        # Generate actions for missing Crowd groups
        for group in validation.missing_groups:
            if group in GUARDRAILS["blocked_groups"]:
                continue
            
            action = OnboardingAction(
                action_id=str(uuid.uuid4())[:8],
                action_type="crowd_group_add",
                user_id=user_id,
                target=group,
                status=ActionStatus.PENDING_APPROVAL if REQUIRE_MANAGER_APPROVAL["crowd_group_add"] 
                       else ActionStatus.APPROVED,
                requires_approval=REQUIRE_MANAGER_APPROVAL["crowd_group_add"],
                approver_email=manager_email,
                created_at=datetime.utcnow().isoformat()
            )
            plan.actions.append(action)

        # Generate actions for missing DGs
        for dg in validation.missing_dgs:
            dg_config = self.distribution_groups.get("distribution_groups", {}).get(dg, {})
            owner = dg_config.get("owner", manager_email)
            
            action = OnboardingAction(
                action_id=str(uuid.uuid4())[:8],
                action_type="dg_add_member",
                user_id=user_id,
                target=dg,
                status=ActionStatus.PENDING_APPROVAL,
                requires_approval=True,  # DG changes always need approval
                approver_email=owner,
                created_at=datetime.utcnow().isoformat()
            )
            plan.actions.append(action)

        # Generate action for region if missing
        if validation.region_status == "MISSING":
            required_regions = project.get("required_regions", [])
            if required_regions:
                action = OnboardingAction(
                    action_id=str(uuid.uuid4())[:8],
                    action_type="region_add",
                    user_id=user_id,
                    target=required_regions[0],  # Default to first required region
                    status=ActionStatus.PENDING_APPROVAL if REQUIRE_MANAGER_APPROVAL["region_change"]
                           else ActionStatus.APPROVED,
                    requires_approval=REQUIRE_MANAGER_APPROVAL["region_change"],
                    approver_email=manager_email,
                    created_at=datetime.utcnow().isoformat()
                )
                plan.actions.append(action)

        # Check guardrails
        if len(plan.actions) > GUARDRAILS["max_groups_per_request"]:
            plan.status = "exceeds_guardrails"
            return plan

        plan.status = "ready"
        return plan

    def execute_plan(self, plan: OnboardingPlan, dry_run: bool = None) -> Dict:
        """
        Executes the onboarding plan, respecting approval requirements.
        """
        if dry_run is None:
            dry_run = AGENT_CONFIG["dry_run_mode"]

        results = {
            "executed": [],
            "pending_approval": [],
            "skipped": [],
            "errors": []
        }

        for action in plan.actions:
            if action.status == ActionStatus.PENDING_APPROVAL:
                # Queue for approval
                self._queue_for_approval(action)
                results["pending_approval"].append({
                    "action_id": action.action_id,
                    "type": action.action_type,
                    "target": action.target,
                    "approver": action.approver_email
                })
            elif action.status == ActionStatus.APPROVED:
                if dry_run:
                    results["executed"].append({
                        "action_id": action.action_id,
                        "type": action.action_type,
                        "target": action.target,
                        "dry_run": True
                    })
                else:
                    success = self._execute_action(action)
                    if success:
                        results["executed"].append({
                            "action_id": action.action_id,
                            "type": action.action_type,
                            "target": action.target
                        })
                    else:
                        results["errors"].append({
                            "action_id": action.action_id,
                            "error": action.error_message
                        })

        return results

    def _queue_for_approval(self, action: OnboardingAction):
        """Adds action to the pending approval queue."""
        approval_request = {
            "action_id": action.action_id,
            "action_type": action.action_type,
            "user_id": action.user_id,
            "target": action.target,
            "approver_email": action.approver_email,
            "created_at": action.created_at,
            "status": "pending"
        }
        self.pending_approvals["pending"].append(approval_request)
        self._save_pending_approvals()
        
        # Send notification (placeholder)
        self._notify_approver(action)

    def _execute_action(self, action: OnboardingAction) -> bool:
        """
        Executes a single action. In production, this would call actual APIs.
        """
        try:
            if action.action_type == "crowd_group_add":
                # Simulate API call: crowd_api.add_user_to_group(action.user_id, action.target)
                print(f"[EXECUTE] Adding {action.user_id} to Crowd group: {action.target}")
                action.status = ActionStatus.COMPLETED
                action.completed_at = datetime.utcnow().isoformat()
                return True

            elif action.action_type == "dg_add_member":
                # Simulate API call: exchange_api.add_to_dg(action.user_id, action.target)
                print(f"[EXECUTE] Adding {action.user_id} to DG: {action.target}")
                action.status = ActionStatus.COMPLETED
                action.completed_at = datetime.utcnow().isoformat()
                return True

            elif action.action_type == "region_add":
                # Simulate API call: ldap_api.set_region(action.user_id, action.target)
                print(f"[EXECUTE] Setting region for {action.user_id}: {action.target}")
                action.status = ActionStatus.COMPLETED
                action.completed_at = datetime.utcnow().isoformat()
                return True

        except Exception as e:
            action.status = ActionStatus.FAILED
            action.error_message = str(e)
            return False

        return False

    def _notify_approver(self, action: OnboardingAction):
        """Sends approval notification. Placeholder for email/Teams integration."""
        print(f"[NOTIFY] Approval request sent to {action.approver_email}")
        print(f"         Action: {action.action_type} - Add {action.user_id} to {action.target}")

    def _save_pending_approvals(self):
        with open(f"{self.data_path}pending_approvals.json", "w") as f:
            json.dump(self.pending_approvals, f, indent=2)
