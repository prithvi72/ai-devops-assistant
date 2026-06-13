"""Centralized configuration for the DevOps AI Assistant."""

# Approval settings
REQUIRE_MANAGER_APPROVAL = {
    "dg_add_member": True,
    "dg_remove_member": True,
    "crowd_group_add": True,
    "crowd_group_remove": True,
    "region_change": True,
    "tool_access_grant": False,  # Auto-approved based on project entitlement
    "tool_access_revoke": True
}

# Notification settings
NOTIFICATIONS = {
    "email_enabled": True,
    "slack_enabled": False,
    "teams_enabled": True
}

# Agent behavior
AGENT_CONFIG = {
    "auto_onboard": True,           # Automatically process onboarding
    "auto_offboard": True,          # Automatically process offboarding
    "dry_run_mode": False,          # If True, simulates actions without executing
    "max_pending_approvals": 50,    # Queue limit
    "approval_timeout_days": 7      # Auto-expire pending approvals
}

# Guardrails
GUARDRAILS = {
    "max_groups_per_request": 10,
    "blocked_groups": ["admin-superusers", "security-admins"],
    "require_project_assignment": True,
    "audit_all_actions": True
}
