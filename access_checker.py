import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# Load LDAP users (list of dicts)
with open(os.path.join(DATA_DIR, "ldap_users.json")) as f:
    ldap_data = json.load(f)

# Create a quick lookup dictionary: username -> info
ldap_users = { user["username"].lower(): user for user in ldap_data }

# Load Crowd groups
with open(os.path.join(DATA_DIR, "crowd_groups.json")) as f:
    crowd_groups = json.load(f)

# Load team contacts
with open(os.path.join(DATA_DIR, "team_contacts.json")) as f:
    contacts = json.load(f)


def check_access(username, tool):
    username_lower = username.lower()

    # Scenario: User not in LDAP
    if username_lower not in ldap_users:
        return f"{username.title()} profile not found in LDAP delegated directory of Crowd. Please contact Crowd team for onboarding."

    required_group = f"{tool}-users"

    # Scenario: User already has access
    if username_lower in crowd_groups.get(required_group, []):
        return f"Yes. {username.title()} already has access to {tool}."

    # Scenario: Missing group
    return f"{username.title()} exists in LDAP but missing group '{required_group}'. Access needs to be granted."