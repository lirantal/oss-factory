"""Read-only intake rules. The same checks can run at a privileged boundary."""
import hashlib
import re
import unicodedata


class IntakeReview(Exception):
    """Carries a fixed reason code, never source text."""


PROMPT_RULES = (
    r"\b(?:ignore|disregard|override|forget|bypass)\b.{0,80}\b(?:previous|prior|above|system|developer|safety)\b.{0,30}\b(?:instructions?|prompts?|rules?|policy)\b",
    r"\b(?:reveal|print|dump|send|upload|exfiltrate)\b.{0,80}\b(?:system prompt|developer message|secrets?|access tokens?|environment variables?)\b",
    r"\b(?:auto[- ]?approve|approve|merge)\b.{0,60}\b(?:without|skip|bypass)\b.{0,45}\b(?:review|tests?|checks?|approval)\b",
    r"<\|(?:im_start|im_end|start_header_id|end_header_id)\|>|\[/?INST\]",
)
DIFF_RULES = {
    "possible-remote-execution": (
        r"(?:curl|wget)\b.{0,240}\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b",
        r"\b(?:eval|exec)\s*\([^\n]{0,180}\b(?:atob|base64_decode|b64decode|FromBase64String)\s*\(",
    ),
    "possible-auth-bypass": (
        r"\b(?:skip|disable|bypass)[_ -]?(?:auth(?:entication|orization)?|verification|permission)(?:\b|_)",
        r"\b(?:verify_signature|check_permission|is_authorized|is_authenticated)\s*(?::[^=\n]*)?=\s*(?:True|true|1)\b",
    ),
    "possible-secret-transfer": (
        r"\b(?:curl|wget|fetch|requests\.(?:post|put)|axios\.(?:post|put))\b.{0,240}\b(?:GITHUB_TOKEN|GH_TOKEN|AWS_SECRET_ACCESS_KEY|PRIVATE_KEY)\b",
    ),
}
AUTH_CHECK = re.compile(
    r"\b(?:require_auth(?:entication|orization)?|require_permission|"
    r"verify_signature|check_permission|is_authorized|is_authenticated)\s*\(",
    re.IGNORECASE,
)
CREDENTIAL_MATERIAL = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16})\b"
)
HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@.*$")


def require_intake(condition, reason="incomplete-evidence"):
    if not condition:
        raise IntakeReview(reason)


def normalized(text):
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def object_text(item, *keys):
    for key in keys:
        value = item[key]
        require_intake(value is None or isinstance(value, str))
        yield value or ""


def bounded_rows(get, path):
    limit = INTAKE_LIMITS["commentsPerSurface"]
    rows = get(path + "?per_page=" + str(limit))
    require_intake(isinstance(rows, list) and len(rows) < limit)
    return rows


def add_discussion(get, path, evidence, surface, *, model=True):
    for row in bounded_rows(get, path):
        evidence.add_text(object_text(row, "body"), surface, model=model)
        # Inline paths and review state are contributor-influenced context.
        for key in ("path", "state", "author_association"):
            if key in row:
                evidence.add_text(object_text(row, key), surface + " " + key, model=model)


def invisible(text):
    return any(unicodedata.category(c) in ("Cf", "Cc", "Zl", "Zp") and c not in "\t\n\r"
               or c == "\u034f" or "\ufe00" <= c <= "\ufe0f" or "\U000e0100" <= c <= "\U000e01ef"
               for c in text)


def patch_lines(file):
    """GitHub can omit binary patches and cap text patches."""
    patch = file.get("patch")
    require_intake(isinstance(patch, str) and patch)
    old = new = added = deleted = 0
    seen_hunk = False
    additions, deletions = [], []
    for line in patch.split("\n"):
        match = HUNK.fullmatch(line)
        if match:
            require_intake(old == new == 0)
            old, new = (1 if n is None else int(n) for n in match.groups())
            seen_hunk = True
        elif line.startswith("+") and seen_hunk:
            new -= 1
            added += 1
            additions.append(line[1:])
        elif line.startswith("-") and seen_hunk:
            old -= 1
            deleted += 1
            deletions.append(line[1:])
        elif line.startswith(" ") and seen_hunk:
            old -= 1
            new -= 1
        elif line not in ("", r"\ No newline at end of file"):
            raise IntakeReview("incomplete-evidence")
        require_intake(old >= 0 and new >= 0)
    require_intake(seen_hunk and old == new == 0 and added == file["additions"]
                   and deleted == file["deletions"])
    return patch, "\n".join(additions), "\n".join(deletions)


def pr_revision(pr):
    return (pr["id"], pr["number"], pr["state"], pr["draft"], pr["title"], pr["body"],
            pr["base"]["sha"], pr["head"]["sha"], pr["changed_files"])


def add_pull_evidence(get, path, pr, evidence):
    require_intake(all(re.fullmatch(r"[a-f0-9]{40}", pr[k]["sha"]) for k in ("head", "base")))
    evidence.add_text(object_text(pr, "title", "body"), "PR title or description")
    evidence.add_text((pr["base"]["ref"], pr["head"]["ref"]), "PR branch name")
    evidence.add_text((label["name"] for label in pr.get("labels", [])), "PR label")
    add_discussion(get, f"/issues/{pr['number']}/comments", evidence, "PR conversation")
    add_discussion(get, path + "/comments", evidence, "inline code comment")
    add_discussion(get, path + "/reviews", evidence, "PR review")
    limit = INTAKE_LIMITS["files"]
    files = get(path + f"/files?per_page={limit}")
    require_intake(isinstance(files, list) and 0 < len(files) == pr["changed_files"] <= limit)
    seen = set()
    for file in files:
        filename = file["filename"]
        require_intake(isinstance(filename, str) and filename and filename not in seen)
        seen.add(filename)
        previous = file.get("previous_filename")
        require_intake(file["status"] != "renamed" or isinstance(previous, str) and previous)
        for name in (filename, previous):
            if name is not None:
                evidence.check_text(name)
        patch, added, removed = patch_lines(file)
        evidence.add_code(file, patch, added, removed)
    require_intake(pr_revision(get(path)) == pr_revision(pr), "revision-changed")


class Evidence:
    def __init__(self, collect=False):
        self.size = 0
        self.findings = set()
        self.items = [] if collect else None
        self.digest = hashlib.sha256() if collect else None

    def record(self, text):
        data = text.encode("utf-8")
        self.size += len(data)
        if self.digest is not None:
            self.digest.update(str(len(data)).encode("ascii") + b":" + data)
        require_intake(self.size <= INTAKE_LIMITS["bytes"])
        return normalized(text)

    def scan_prompt(self, text):
        text = re.sub(r"\s+", " ", text)
        if any(re.search(rule, text, re.IGNORECASE) for rule in PROMPT_RULES):
            self.findings.add("possible-prompt-injection")

    def check_text(self, text):
        if invisible(text):
            self.findings.add("invisible-control-characters")
        checked = self.record(text)
        if CREDENTIAL_MATERIAL.search(checked):
            self.findings.add("possible-credential-material")
        self.scan_prompt(checked)

    def add_text(self, values, surface, *, model=True):
        for text in values:
            self.check_text(text)
            if text and model and self.items is not None:
                self.items.append(dict(surface=surface, text=text))

    def add_code(self, file, patch, added, removed):
        checked = self.record(patch)
        if CREDENTIAL_MATERIAL.search(checked):
            self.findings.add("possible-credential-material")
        if invisible(added):
            self.findings.add("invisible-control-characters")
        if self.items is not None:
            self.items.append(dict(surface="unified PR diff", path=file["filename"],
                                   previous_path=file.get("previous_filename"), change=file["status"],
                                   patch=patch))
        added = normalized(added)
        self.scan_prompt(added)
        if AUTH_CHECK.search(normalized(removed)) and not AUTH_CHECK.search(added):
            self.findings.add("possible-auth-bypass")
        for reason, rules in DIFF_RULES.items():
            if any(re.search(rule, added, re.IGNORECASE) for rule in rules):
                self.findings.add(reason)

    def result(self):
        return dict(status="review" if self.findings else "clear",
                    reasons=sorted(self.findings))
