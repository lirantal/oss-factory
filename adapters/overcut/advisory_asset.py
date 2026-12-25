"""Private, instance-local handoff. No network or GitHub credentials required."""
import json
import os
import re
from pathlib import Path

ASSET = Path("/agent-files/orchestration/assets/advisory-task.json")


def validate_task(task, env, targets):
    target = targets.get(env["REPO"])
    if (not target or set(task) != {"repository", "base", "sha", "issue", "command",
                                    "advisory", "summary", "files"}
            or task["repository"] != target["repo"] or task["base"] != target["base"]
            or env["ACTOR"] != target["repo"].split("/")[0]
            or task["issue"] != env["ISSUE"] or not task["issue"].isdigit()
            or task["command"] != env["COMMENT"] or not task["command"].isdigit()
            or env["BODY"].strip() != "/advisory-intake " + task["advisory"]
            or not re.fullmatch(r"GHSA-(?:[23456789cfghjmpqrvwx]{4}-){2}[23456789cfghjmpqrvwx]{4}", task["advisory"])
            or not re.fullmatch("[a-f0-9]{40}", task["sha"])
            or not isinstance(task["summary"], str) or not 8 <= len(task["summary"]) <= 240
            or not isinstance(task["files"], list) or len(task["files"]) > 6
            or any(len(f) > 160 or not re.fullmatch(r"(?:[a-zA-Z0-9_-]+/){0,8}[a-zA-Z0-9_-]+[.][a-z]+", f)
                   for f in task["files"])):
        raise ValueError("Invalid advisory task binding")


def save_task(task, env, targets, path=ASSET):
    validate_task(task, env, targets)
    with path.open("x", encoding="utf-8") as dest:
        json.dump(task, dest, ensure_ascii=True)


def check_task(env, targets, path=ASSET):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Missing or invalid private task")
    validate_task(json.loads(path.read_text(encoding="utf-8")), env, targets)
