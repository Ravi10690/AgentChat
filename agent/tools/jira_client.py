"""
Shared Jira Cloud REST API v3 client helpers (auth, request, ADF formatting).

Auth: Jira Cloud uses Basic Auth with your account EMAIL as the username and an
API TOKEN as the password. Create a token at:
    https://id.atlassian.com/manage-profile/security/api-tokens

Config (env vars):
    JIRA_BASE_URL   e.g. https://your-domain.atlassian.net
    JIRA_EMAIL      your Atlassian account email
    JIRA_API_TOKEN  the API token (not your password)
"""

import os
import httpx

_HEADERS = {"Accept": "application/json", "Content-Type": "application/json"}


def jira_config():
    """Read Jira config from env. Returns (base_url, auth) or (None, None)."""
    base = os.getenv("JIRA_BASE_URL")
    email = os.getenv("JIRA_EMAIL")
    token = os.getenv("JIRA_API_TOKEN")
    if not (base and email and token):
        return None, None
    return base.rstrip("/"), httpx.BasicAuth(email, token)


def jira_request(method: str, path: str, *, json=None, params=None):
    """Perform a Jira REST call. Returns (data, error_string)."""
    base, auth = jira_config()
    if not base:
        return None, (
            "❌ Jira not configured. Set JIRA_BASE_URL, JIRA_EMAIL, and "
            "JIRA_API_TOKEN in your .env file."
        )
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.request(
                method,
                f"{base}{path}",
                headers=_HEADERS,
                auth=auth,
                json=json,
                params=params,
            )
        if resp.status_code >= 400:
            return None, f"❌ Jira API error {resp.status_code}: {resp.text[:500]}"
        data = resp.json() if resp.content else {}
        return data, None
    except Exception as e:  # noqa: BLE001
        return None, f"❌ Jira request failed: {e}"


def jira_adf(text: str) -> dict:
    """Wrap plain text in Atlassian Document Format (required for description/comment bodies)."""
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": text}]}
        ],
    }
