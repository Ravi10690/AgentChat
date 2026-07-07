"""
Jira Cloud issue CRUD + search tools for the agent (REST API v3 via httpx).

See jira_client.py for auth/config details. Project ("space") management lives
in jira_project_tools.py; transitions/assignment/comments/links live in
jira_issue_edit_tools.py.
"""

from langchain_core.tools import tool

from .jira_client import jira_adf, jira_request


def _fmt_issue_line(issue: dict) -> str:
    fields = issue.get("fields", {})
    status = (fields.get("status") or {}).get("name", "?")
    assignee = fields.get("assignee")
    who = assignee["displayName"] if assignee else "Unassigned"
    itype = (fields.get("issuetype") or {}).get("name", "")
    itype = f" {itype}" if itype else ""
    return f"- {issue['key']}: {fields.get('summary', '')} [{status}{itype}] — {who}"


@tool
def jira_test_connection() -> str:
    """Verify Jira auth + base URL by fetching the current user's profile."""
    data, err = jira_request("GET", "/rest/api/3/myself")
    if err:
        return err
    return f"✅ Connected to Jira as {data.get('displayName')} ({data.get('emailAddress')})"


@tool
def jira_search_issues(jql: str, max_results: int = 10) -> str:
    """
    Search Jira issues with a JQL query.

    Args:
        jql: A JQL query, e.g. "project=SCRUM AND status='To Do' ORDER BY created DESC".
        max_results: Max issues to return (default 10).

    Returns:
        A formatted list of matching issues (key, summary, status, assignee).
    """
    payload = {
        "jql": jql,
        "maxResults": max_results,
        "fields": ["summary", "status", "assignee", "issuetype"],
    }
    data, err = jira_request("POST", "/rest/api/3/search/jql", json=payload)
    if err:
        return err
    issues = data.get("issues", [])
    if not issues:
        return f"No issues found for JQL: {jql}"
    lines = [f"📋 {len(issues)} issue(s) for: {jql}"]
    lines += [_fmt_issue_line(i) for i in issues]
    return "\n".join(lines)


@tool
def jira_list_project_issues(project_key: str, max_results: int = 10) -> str:
    """
    List the most recent issues in a Jira project.

    Args:
        project_key: The project key, e.g. "SCRUM".
        max_results: Max issues to return (default 10).
    """
    jql = f"project={project_key} ORDER BY created DESC"
    return jira_search_issues.func(jql, max_results)


@tool
def jira_get_issue(issue_key: str) -> str:
    """
    Fetch a single Jira issue by key (e.g. "SCRUM-123").

    Returns key, summary, status, type, assignee, and description text.
    """
    data, err = jira_request("GET", f"/rest/api/3/issue/{issue_key}")
    if err:
        return err
    f = data.get("fields", {})
    status = (f.get("status") or {}).get("name", "?")
    itype = (f.get("issuetype") or {}).get("name", "?")
    assignee = f.get("assignee")
    who = assignee["displayName"] if assignee else "Unassigned"
    return (
        f"**{data['key']}** — {f.get('summary', '')}\n"
        f"Type: {itype} | Status: {status} | Assignee: {who}"
    )


@tool
def jira_create_issue(
    project_key: str,
    summary: str,
    issue_type: str = "Task",
    description: str = "",
    parent_key: str = "",
) -> str:
    """
    Create a new Jira issue.

    Args:
        project_key: Project key, e.g. "SCRUM".
        summary: Short title for the issue.
        issue_type: One of Task, Story, Bug, Epic, Subtask (default "Task").
        description: Optional longer description (plain text).
        parent_key: Optional parent issue key (e.g. an Epic) to nest this under.
    """
    fields = {
        "project": {"key": project_key},
        "summary": summary,
        "issuetype": {"name": issue_type},
    }
    if description:
        fields["description"] = jira_adf(description)
    if parent_key:
        fields["parent"] = {"key": parent_key}
    data, err = jira_request("POST", "/rest/api/3/issue", json={"fields": fields})
    if err:
        return err
    return f"✅ Created {issue_type} {data.get('key')}: {summary}"


@tool
def jira_update_issue(issue_key: str, summary: str = "", description: str = "") -> str:
    """
    Update an existing Jira issue's summary and/or description.

    Args:
        issue_key: The issue key, e.g. "SCRUM-123".
        summary: New summary (leave empty to keep current).
        description: New description in plain text (leave empty to keep current).
    """
    fields = {}
    if summary:
        fields["summary"] = summary
    if description:
        fields["description"] = jira_adf(description)
    if not fields:
        return "⚠️ Nothing to update — provide a summary and/or description."
    _, err = jira_request("PUT", f"/rest/api/3/issue/{issue_key}", json={"fields": fields})
    if err:
        return err
    return f"✅ Updated {issue_key}"


@tool
def jira_delete_issue(issue_key: str) -> str:
    """Delete a Jira issue by key (e.g. "SCRUM-123"). This is irreversible."""
    _, err = jira_request("DELETE", f"/rest/api/3/issue/{issue_key}")
    if err:
        return err
    return f"🗑️ Deleted {issue_key}"


@tool
def jira_list_feature_children(parent_key: str, max_results: int = 50) -> str:
    """
    List the child issues (stories/bugs) under a parent feature/Epic.

    Args:
        parent_key: The parent issue key, e.g. an Epic "SCRUM-1".
        max_results: Max children to return (default 50).
    """
    jql = f"parent = {parent_key} ORDER BY created ASC"
    return jira_search_issues.func(jql, max_results)


JIRA_TOOLS = [
    jira_test_connection,
    jira_search_issues,
    jira_list_project_issues,
    jira_get_issue,
    jira_create_issue,
    jira_update_issue,
    jira_delete_issue,
    jira_list_feature_children,
]
