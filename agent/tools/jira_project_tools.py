"""
Jira Cloud project ("space") management tools — list, inspect, create, delete
projects. Note: Jira Cloud calls these "projects"; "space" is Confluence
terminology, but the concept maps 1:1 for Jira purposes.

Docs: https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-projects/
"""

from langchain_core.tools import tool

from .jira_client import jira_request


@tool
def jira_list_projects(max_results: int = 50) -> str:
    """List Jira projects visible to the authenticated user."""
    data, err = jira_request(
        "GET", "/rest/api/3/project/search", params={"maxResults": max_results}
    )
    if err:
        return err
    projects = data.get("values", [])
    if not projects:
        return "No projects found."
    lines = [f"📁 {len(projects)} project(s):"]
    lines += [
        f"- {p['key']}: {p['name']} ({p.get('projectTypeKey', '?')})" for p in projects
    ]
    return "\n".join(lines)


@tool
def jira_get_project(project_key: str) -> str:
    """Fetch details of a single Jira project by key, e.g. "SCRUM"."""
    data, err = jira_request("GET", f"/rest/api/3/project/{project_key}")
    if err:
        return err
    lead = (data.get("lead") or {}).get("displayName", "Unassigned")
    return (
        f"**{data['key']}** — {data.get('name', '')}\n"
        f"Type: {data.get('projectTypeKey', '?')} | Lead: {lead}\n"
        f"{data.get('description', '')}"
    )


@tool
def jira_create_project(
    key: str,
    name: str,
    project_type_key: str = "software",
    project_template_key: str = "com.pyxis.greenhopper.jira:gh-simplified-scrum-classic",
    lead_account_id: str = "",
    description: str = "",
) -> str:
    """
    Create a new Jira project ("space").

    Args:
        key: Short unique project key, e.g. "ENG" (2-10 uppercase letters).
        name: Project display name.
        project_type_key: "software", "business", or "service_desk" (default "software").
        project_template_key: Template id — "com.pyxis.greenhopper.jira:gh-simplified-scrum-classic"
            (team-managed Scrum, default) or "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic"
            (team-managed Kanban). If creation fails with a template error, check an existing
            project of the desired type via jira_get_project to find the right template id for
            this site.
        lead_account_id: Atlassian accountId of the project lead (use jira_find_user to look one
            up). Defaults to the authenticated user if left blank.
        description: Optional project description.
    """
    lead = lead_account_id
    if not lead:
        me, err = jira_request("GET", "/rest/api/3/myself")
        if err:
            return err
        lead = me.get("accountId", "")
    payload = {
        "key": key,
        "name": name,
        "projectTypeKey": project_type_key,
        "projectTemplateKey": project_template_key,
        "leadAccountId": lead,
    }
    if description:
        payload["description"] = description
    data, err = jira_request("POST", "/rest/api/3/project", json=payload)
    if err:
        return err
    return f"✅ Created project {data.get('key', key)}: {name}"


@tool
def jira_delete_project(project_key: str) -> str:
    """Delete a Jira project by key. This is irreversible and deletes all its issues."""
    _, err = jira_request("DELETE", f"/rest/api/3/project/{project_key}")
    if err:
        return err
    return f"🗑️ Deleted project {project_key}"


JIRA_PROJECT_TOOLS = [
    jira_list_projects,
    jira_get_project,
    jira_create_project,
    jira_delete_project,
]
