from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_REPO_ROOT / ".env")


@dataclass(frozen=True)
class JiraConfig:
    base_url: str
    email: str
    api_token: str


def jira_config() -> JiraConfig:
    base_url = os.environ.get("JIRA_BASE_URL")
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_API_TOKEN")
    missing = [k for k, v in {"JIRA_BASE_URL": base_url, "JIRA_EMAIL": email, "JIRA_API_TOKEN": token}.items() if not v]
    if missing:
        raise RuntimeError(f"Missing JIRA env vars: {', '.join(missing)}. See .env.example.")
    return JiraConfig(base_url=base_url, email=email, api_token=token)
