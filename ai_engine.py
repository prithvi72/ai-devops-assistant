from access_checker import check_access, contacts, ldap_users
import re

def process_query(query):

    query_lower = query.lower()

    # --- Identify user dynamically from LDAP ---
    username = None
    found_in_ldap = False
    for uname in ldap_users.keys():
        # Match username in query (case-insensitive)
        if re.search(r"\b" + re.escape(uname.lower()) + r"\b", query_lower):
            username = uname
            found_in_ldap = True
            break

    # --- Identify tool ---
    tool = None
    if "jenkins" in query_lower:
        tool = "jenkins"
    elif "bitbucket" in query_lower:
        tool = "bitbucket"
    elif "crowd" in query_lower:
        tool = "crowd"

    # --- Access check questions ---
    if "access" in query_lower and tool:
        # If username was found in LDAP, check normally
        if username:
            return check_access(username, tool)
        else:
            # Username not found in LDAP → show Crowd onboarding message
            # Try to extract the name from query using simple regex
            match = re.search(r"does (.+?) have", query_lower)
            user_in_query = match.group(1).title() if match else "User"
            return f"{user_in_query} profile not found in LDAP delegated directory of Crowd. Please contact Crowd team for onboarding."

    # --- Contact lookup ---
    if "reachout" in query_lower or "contact" in query_lower:

        response = ""

        if "jenkins" in query_lower:
            c = contacts["jenkins"]
            response += f"Jenkins → Manager: {c['manager']} | DG: {c['dg']} | Email: {c['email']}\n\n"

        if "bitbucket" in query_lower:
            c = contacts["bitbucket"]
            response += f"Bitbucket → Manager: {c['manager']} | DG: {c['dg']} | Email: {c['email']}\n\n"

        if "crowd" in query_lower:
            c = contacts["crowd"]
            response += f"Crowd → Manager: {c['manager']} | DG: {c['dg']} | Email: {c['email']}"

        return response.strip()

    return "I couldn't understand the request."