"""
Jira Cloud issue-editing tools beyond basic CRUD: user lookup, workflow
transitions, assignment, comments, and issue links.

Docs:
    https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-users/
    https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/
    https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-comments/
    https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-links/
"""

from langchain_core.tools import tool

from .jira_client import jira_adf, jira_request


@tool
def jira_find_user(query: str) -> str:
    """
    Search for a Jira user by name or email to get their accountId
    (needed for jira_assign_issue and jira_create_project).
    """
    data, err = jira_request("GET", "/rest/api/3/user/search", params={"query": query})
    if err:
        return err
    if not data:
        return f"No users found for: {query}"
    lines = [f"👤 {len(data)} user(s) for: {query}"]
    lines += [
        f"- {u.get('displayName')} <{u.get('emailAddress', '?')}> accountId={u.get('accountId')}"
        for u in data
    ]
    return "\n".join(lines)


@tool
def jira_get_transitions(issue_key: str) -> str:
    """List the workflow transitions currently available for an issue."""
    data, err = jira_request("GET", f"/rest/api/3/issue/{issue_key}/transitions")
    if err:
        return err
    transitions = data.get("transitions", [])
    if not transitions:
        return f"No transitions available for {issue_key}."
    lines = [f"🔀 Transitions for {issue_key}:"]
    lines += [f"- {t['name']} (id={t['id']}) → {t['to']['name']}" for t in transitions]
    return "\n".join(lines)


@tool
def jira_transition_issue(issue_key: str, transition_name: str) -> str:
    """
    Move an issue to a new workflow status by transition name (e.g. "Done", "In Progress").

    Use jira_get_transitions first if unsure which transition names are valid for this issue.
    """
    data, err = jira_request("GET", f"/rest/api/3/issue/{issue_key}/transitions")
    if err:
        return err
    match = next(
        (t for t in data.get("transitions", []) if t["name"].lower() == transition_name.lower()),
        None,
    )
    if not match:
        available = ", ".join(t["name"] for t in data.get("transitions", []))
        return f"❌ No transition named '{transition_name}' for {issue_key}. Available: {available}"
    _, err = jira_request(
        "POST",
        f"/rest/api/3/issue/{issue_key}/transitions",
        json={"transition": {"id": match["id"]}},
    )
    if err:
        return err
    return f"✅ Transitioned {issue_key} to {match['to']['name']}"


@tool
def jira_assign_issue(issue_key: str, account_id: str = "") -> str:
    """
    Assign (or unassign) an issue.

    Args:
        issue_key: The issue key, e.g. "SCRUM-123".
        account_id: Atlassian accountId of the assignee (use jira_find_user to look one up).
            Leave blank to unassign the issue.
    """
    _, err = jira_request(
        "PUT",
        f"/rest/api/3/issue/{issue_key}/assignee",
        json={"accountId": account_id or None},
    )
    if err:
        return err
    return f"✅ Assigned {issue_key} to {account_id}" if account_id else f"✅ Unassigned {issue_key}"


@tool
def jira_add_comment(issue_key: str, body: str) -> str:
    """Add a comment to a Jira issue."""
    data, err = jira_request(
        "POST", f"/rest/api/3/issue/{issue_key}/comment", json={"body": jira_adf(body)}
    )
    if err:
        return err
    return f"✅ Added comment {data.get('id')} to {issue_key}"


@tool
def jira_delete_comment(issue_key: str, comment_id: str) -> str:
    """Delete a comment from a Jira issue by its comment id (see jira_add_comment output)."""
    _, err = jira_request("DELETE", f"/rest/api/3/issue/{issue_key}/comment/{comment_id}")
    if err:
        return err
    return f"🗑️ Deleted comment {comment_id} from {issue_key}"


@tool
def jira_list_issue_links(issue_key: str) -> str:
    """List the issue links (blocks, relates to, duplicates, etc.) on an issue."""
    data, err = jira_request(
        "GET", f"/rest/api/3/issue/{issue_key}", params={"fields": "issuelinks"}
    )
    if err:
        return err
    links = data.get("fields", {}).get("issuelinks", [])
    if not links:
        return f"No links on {issue_key}."
    lines = [f"🔗 Links on {issue_key}:"]
    for link in links:
        if "outwardIssue" in link:
            other = link["outwardIssue"]["key"]
            rel = link["type"]["outward"]
        else:
            other = link["inwardIssue"]["key"]
            rel = link["type"]["inward"]
        lines.append(f"- {rel} {other} (linkId={link['id']})")
    return "\n".join(lines)


@tool
def jira_link_issues(inward_key: str, outward_key: str, link_type: str = "Relates") -> str:
    """
    Link two issues together.

    Args:
        inward_key: Key of the inward issue, e.g. "SCRUM-1".
        outward_key: Key of the outward issue, e.g. "SCRUM-2".
        link_type: Link type name, e.g. "Relates", "Blocks", "Duplicate" (default "Relates").
    """
    _, err = jira_request(
        "POST",
        "/rest/api/3/issueLink",
        json={
            "type": {"name": link_type},
            "inwardIssue": {"key": inward_key},
            "outwardIssue": {"key": outward_key},
        },
    )
    if err:
        return err
    return f"✅ Linked {inward_key} ↔ {outward_key} ({link_type})"


@tool
def jira_delete_issue_link(link_id: str) -> str:
    """Remove an issue link by its linkId (see jira_list_issue_links output)."""
    _, err = jira_request("DELETE", f"/rest/api/3/issueLink/{link_id}")
    if err:
        return err
    return f"🗑️ Deleted issue link {link_id}"


JIRA_ISSUE_EDIT_TOOLS = [
    jira_find_user,
    jira_get_transitions,
    jira_transition_issue,
    jira_assign_issue,
    jira_add_comment,
    jira_delete_comment,
    jira_list_issue_links,
    jira_link_issues,
    jira_delete_issue_link,
]
