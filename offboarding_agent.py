"""
Automated offboarding agent that revokes all access and confirms removal.
"""

import json
from datetime import datetime
from typing import Dict, List
from dataclasses import dataclass, field

from profile_validator import ProfileValidator
from config import REQUIRE_MANAGER_APPROVAL, GUARDRAILS


@dataclass
class OffboardingResult:
    user_id: str
    revoked_groups: List[str] = field(default_factory=list)
    revoked_dgs: List[str] = field(default_factory=list)
    revoked_tools: List[str] = field(default_factory=list)
    pending_approval: List[Dict] = field(default_factory=list)
    verification_status: str = "pending"
    errors: List[str] = field(default_factory=list)


class OffboardingAgent:
    def __init__(self, data_path: str = "data/"):
        self.data_path = data_path
        self.validator = ProfileValidator(data_path)
        self._load_data()

    def _load_data(self):
        with open(f"{self.data_path}crowd_groups.json") as f:
            self.crowd_groups = json.load(f)
        with open(f"{self.data_path}distribution_groups.json") as f:
            self.distribution_groups = json.load(f)

    def create_offboarding_plan(self, user_id: str, manager_email: str) -> Dict:
        """
        Identifies all access to revoke for a departing user.
        """
        plan = {
            "user_id": user_id,
            "manager_email": manager_email,
            "crowd_groups_to_remove": [],
            "dgs_to_remove": [],
            "requires_approval": [],
            "created_at": datetime.utcnow().isoformat()
        }

        # Find all Crowd group memberships
        for group_name, group_data in self.crowd_groups.get("groups", {}).items():
            if user_id.lower() in [m.lower() for m in group_data.get("members", [])]:
                plan["crowd_groups_to_remove"].append(group_name)
                if REQUIRE_MANAGER_APPROVAL["crowd_group_remove"]:
                    plan["requires_approval"].append({
                        "type": "crowd_group_remove",
                        "target": group_name,
                        "approver": manager_email
                    })

        # Find all DG memberships
        for dg_name, dg_data in self.distribution_groups.get("distribution_groups", {}).items():
            if user_id.lower() in [m.lower() for m in dg_data.get("members", [])]:
                plan["dgs_to_remove"].append(dg_name)
                owner = dg_data.get("owner", manager_email)
                plan["requires_approval"].append({
                    "type": "dg_remove_member",
                    "target": dg_name,
                    "approver": owner
                })

        return plan

    def execute_offboarding(self, plan: Dict, dry_run: bool = False) -> OffboardingResult:
        """
        Executes the offboarding plan and verifies access removal.
        """
        result = OffboardingResult(user_id=plan["user_id"])

        # Process Crowd group removals
        for group in plan["crowd_groups_to_remove"]:
            if REQUIRE_MANAGER_APPROVAL["crowd_group_remove"]:
                result.pending_approval.append({
                    "type": "crowd_group_remove",
                    "target": group,
                    "status": "awaiting_approval"
                })
            else:
                if not dry_run:
                    success = self._remove_from_crowd_group(plan["user_id"], group)
                    if success:
                        result.revoked_groups.append(group)
                    else:
                        result.errors.append(f"Failed to remove from {group}")
                else:
                    result.revoked_groups.append(f"{group} (dry-run)")

        # Process DG removals (always requires approval)
        for dg in plan["dgs_to_remove"]:
            result.pending_approval.append({
                "type": "dg_remove_member",
                "target": dg,
                "status": "awaiting_approval"
            })

        return result

    def verify_access_revoked(self, user_id: str) -> Dict:
        """
        Confirms all access has been successfully revoked.
        """
        verification = {
            "user_id": user_id,
            "verified_at": datetime.utcnow().isoformat(),
            "remaining_access": [],
            "fully_revoked": True
        }

        # Check Crowd groups
        for group_name, group_data in self.crowd_groups.get("groups", {}).items():
            if user_id.lower() in [m.lower() for m in group_data.get("members", [])]:
                verification["remaining_access"].append({
                    "type": "crowd_group",
                    "name": group_name
                })
                verification["fully_revoked"] = False

        # Check DGs
        for dg_name, dg_data in self.distribution_groups.get("distribution_groups", {}).items():
            if user_id.lower() in [m.lower() for m in dg_data.get("members", [])]:
                verification["remaining_access"].append({
                    "type": "distribution_group",
                    "name": dg_name
                })
                verification["fully_revoked"] = False

        # Check LDAP status
        ldap_user = self.validator._find_ldap_user(user_id)
        if ldap_user and ldap_user.get("active", True):
            verification["remaining_access"].append({
                "type": "ldap_account",
                "status": "still_active"
            })
            verification["fully_revoked"] = False

        return verification

    def _remove_from_crowd_group(self, user_id: str, group: str) -> bool:
        """Simulates removing user from Crowd group."""
        print(f"[EXECUTE] Removing {user_id} from Crowd group: {group}")
        return True
