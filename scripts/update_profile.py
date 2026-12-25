#!/usr/bin/env python3
"""Refresh the generated project and language sections in the profile README."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime

USERNAME = os.getenv("GITHUB_USERNAME", "mehtasarvesh123")
README_PATH = "README.md"
PROJECT_LIMIT = 5
PROJECT_START = "<!-- AUTO-PROJECTS-START -->"
PROJECT_END = "<!-- AUTO-PROJECTS-END -->"
TECH_START = "<!-- AUTO-TECH-START -->"
TECH_END = "<!-- AUTO-TECH-END -->"


def github_get(url: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USERNAME + "-profile-readme-updater",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("GitHub API returned HTTP " + str(exc.code) + ": " + details) from exc


def fetch_repositories():
    repositories = []
    for page in range(1, 6):
        query = urllib.parse.urlencode({
            "per_page": 100,
            "page": page,
            "sort": "pushed",
            "direction": "desc",
            "type": "owner",
        })
        batch = github_get("https://api.github.com/users/" + USERNAME + "/repos?" + query)
        if not batch:
            break
        repositories.extend(batch)
        if len(batch) < 100:
            break
    return repositories


def clean_cell(value: str, limit: int | None = None) -> str:
    text = (
        str(value or "")
        .replace("|", r"\|")
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )
    if limit and len(text) > limit:
        text = text[: limit - 1].rsplit(" ", 1)[0] + "…"
    return text


def project_markdown(repositories) -> str:
    selected = [
        item for item in repositories
        if not item.get("fork")
        and not item.get("archived")
        and item.get("name", "").lower() != USERNAME.lower()
    ]
    selected.sort(
        key=lambda item: item.get("pushed_at") or item.get("updated_at") or "",
        reverse=True,
    )
    selected = selected[:PROJECT_LIMIT]

    if not selected:
        return "_No public, non-fork projects found yet._"

    lines = []
    for item in selected:
        pushed = item.get("pushed_at") or item.get("updated_at")
        try:
            date = datetime.fromisoformat(pushed.replace("Z", "+00:00")).date().isoformat()
        except (ValueError, AttributeError):
            date = "date unavailable"

        name = clean_cell(item.get("name"))
        description = clean_cell(item.get("description"), 116) or "Project description not added yet"
        language = clean_cell(item.get("language")) or "Language not detected"
        stars = item.get("stargazers_count", 0)
        stars_label = " · " + str(stars) + " stars" if stars else ""
        lines.append(
            "- **[" + name + "](" + item["html_url"] + ")**"
            + " · **" + language + "**"
            + stars_label
            + " · updated " + date
            + "\n  " + description
        )
    return "\n".join(lines)


def technology_markdown(repositories) -> str:
    languages = Counter(
        item.get("language")
        for item in repositories
        if not item.get("fork")
        and not item.get("archived")
        and item.get("name", "").lower() != USERNAME.lower()
        and item.get("language")
    )
    if not languages:
        return "_Language data will appear when public repositories have detectable primary languages._"

    badges = []
    for language, count in languages.most_common(6):
        slug = urllib.parse.quote(language, safe="")
        label = "repos" if count != 1 else "repo"
        badges.append(
            "![" + language + "](https://img.shields.io/badge/"
            + slug + "-" + str(count) + "%20" + label
            + "-2563eb?style=flat-square)"
        )
    return " ".join(badges) + (
        "\n\n<sub>Automatically counted from active, public, non-fork repositories. "
        "Repository language metadata is not a proficiency score.</sub>"
    )


def replace_section(content: str, start: str, end: str, replacement: str) -> str:
    start_index = content.find(start)
    end_index = content.find(end)
    if start_index == -1 or end_index == -1 or end_index < start_index:
        raise RuntimeError("Missing or invalid README markers: " + start + " / " + end)
    body_start = start_index + len(start)
    return content[:body_start] + "\n" + replacement.strip() + "\n" + content[end_index:]


def main():
    if not os.path.isfile(README_PATH):
        raise RuntimeError("README.md was not found in the repository root.")

    repositories = fetch_repositories()
    with open(README_PATH, "r", encoding="utf-8") as file:
        content = file.read()

    content = replace_section(
        content, PROJECT_START, PROJECT_END, project_markdown(repositories)
    )
    content = replace_section(
        content, TECH_START, TECH_END, technology_markdown(repositories)
    )

    with open(README_PATH, "w", encoding="utf-8", newline="\n") as file:
        file.write(content)

    print("Updated profile from " + str(len(repositories)) + " public repositories.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Profile update failed: " + str(error), file=sys.stderr)
        sys.exit(1)
