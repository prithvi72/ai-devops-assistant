"""
Validates user profiles across LDAP, Crowd, regions, and project entitlements.
Identifies missing configurations that prevent tool visibility.
"""

import json
from typing import Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    user_id: str
    is_valid: bool
    ldap_status: str
    crowd_status: str
    region_status: str
    missing_groups: List[str] = field(default_factory=list)
    missing_dgs: List[str] = field(default_factory=list)
    missing_tools: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class ProfileValidator:
    def __init__(self, data_path: str = "data/"):
        self.data_path = data_path
        self._load_data()

    def _load_data(self):
        with open(f"{self.data_path}ldap_users.json") as f:
            self.ldap_users = json.load(f)
        with open(f"{self.data_path}crowd_groups.json") as f:
            self.crowd_groups = json.load(f)
        with open(f"{self.data_path}project_entitlements.json") as f:
            self.project_entitlements = json.load(f)
        with open(f"{self.data_path}region_profiles.json") as f:
            self.region_profiles = json.load(f)
        with open(f"{self.data_path}distribution_groups.json") as f:
            self.distribution_groups = json.load(f)

    def validate_user(self, user_id: str, project_id: Optional[str] = None) -> ValidationResult:
        """
        Comprehensive validation of a user's profile across all systems.
        """
        result = ValidationResult(user_id=user_id, is_valid=True, 
                                  ldap_status="", crowd_status="", region_status="")

        # Step 1: LDAP validation
        ldap_user = self._find_ldap_user(user_id)
        if not ldap_user:
            result.is_valid = False
            result.ldap_status = "NOT_FOUND"
            result.errors.append(f"User '{user_id}' not found in LDAP directory")
            result.recommendations.append("Contact Crowd team for LDAP onboarding")
            return result
        
        result.ldap_status = "ACTIVE" if ldap_user.get("active", True) else "INACTIVE"

        # Step 2: Region validation
        user_region = ldap_user.get("region")
        if not user_region:
            result.is_valid = False
            result.region_status = "MISSING"
            result.errors.append("Region profile is missing - tools may not be visible")
            result.recommendations.append("Add region profile to enable tool visibility")
        elif user_region not in self.region_profiles.get("regions", {}):
            result.is_valid = False
            result.region_status = "INVALID"
            result.errors.append(f"Region '{user_region}' is not configured")
        else:
            result.region_status = "VALID"

        # Step 3: Crowd group validation
        user_groups = self._get_user_crowd_groups(user_id)
        if not user_groups:
            result.crowd_status = "NO_GROUPS"
            result.recommendations.append("User has no Crowd group memberships")
        else:
            result.crowd_status = "ACTIVE"

        # Step 4: Project-specific validation
        if project_id:
            self._validate_project_entitlements(result, user_id, project_id, user_groups)

        # Step 5: DG membership check
        self._validate_dg_memberships(result, user_id, project_id)

        return result

    def _find_ldap_user(self, user_id: str) -> Optional[Dict]:
        for user in self.ldap_users.get("users", []):
            if user.get("username", "").lower() == user_id.lower():
                return user
            if user.get("email", "").lower().startswith(user_id.lower()):
                return user
        return None

    def _get_user_crowd_groups(self, user_id: str) -> List[str]:
        groups = []
        for group_name, group_data in self.crowd_groups.get("groups", {}).items():
            if user_id.lower() in [m.lower() for m in group_data.get("members", [])]:
                groups.append(group_name)
        return groups

    def _validate_project_entitlements(self, result: ValidationResult, user_id: str, 
                                        project_id: str, user_groups: List[str]):
        project = self.project_entitlements.get("projects", {}).get(project_id)
        if not project:
            result.errors.append(f"Project '{project_id}' not found in entitlements")
            return

        # Check required Crowd groups
        required_groups = project.get("default_crowd_groups", [])
        for group in required_groups:
            if group not in user_groups:
                result.missing_groups.append(group)
                result.is_valid = False

        # Check required tools based on groups
        required_tools = project.get("required_tools", [])
        tool_group_mapping = {
            "Jenkins": "jenkins-users",
            "Bitbucket": "bitbucket-users",
            "Confluence": "confluence-users",
            "SonarQube": "sonarqube-users",
            "Artifactory": "artifactory-users"
        }
        for tool in required_tools:
            group = tool_group_mapping.get(tool)
            if group and group not in user_groups:
                result.missing_tools.append(tool)

        if result.missing_groups:
            result.recommendations.append(
                f"Request access to groups: {', '.join(result.missing_groups)}"
            )

    def _validate_dg_memberships(self, result: ValidationResult, user_id: str, 
                                  project_id: Optional[str]):
        if not project_id:
            return

        project = self.project_entitlements.get("projects", {}).get(project_id, {})
        required_dgs = project.get("required_dgs", [])

        for dg_name in required_dgs:
            dg = self.distribution_groups.get("distribution_groups", {}).get(dg_name)
            if dg and user_id.lower() not in [m.lower() for m in dg.get("members", [])]:
                result.missing_dgs.append(dg_name)
                result.is_valid = False

        if result.missing_dgs:
            result.recommendations.append(
                f"Request DG membership: {', '.join(result.missing_dgs)} (requires manager approval)"
            )

    def get_visible_tools(self, user_id: str) -> List[str]:
        """Returns tools visible to user based on their region profile."""
        ldap_user = self._find_ldap_user(user_id)
        if not ldap_user:
            return []

        region = ldap_user.get("region")
        if not region:
            return []  # No tools visible without region

        region_config = self.region_profiles.get("regions", {}).get(region, {})
        return region_config.get("tools_visible", [])
