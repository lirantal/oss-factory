"""Compile the Issue to PR supervisor's current-instance verification rule."""

HEADING = "Mandatory Bug Verification override for the default path, conditional routing and completion criteria:"
TRIAGE_BEFORE = "For actionable bugs or regressions recommend Bug Verification first even with an existing RCA or design."
TRIAGE_AFTER = (
    "For actionable bugs or regressions recommend Bug Verification as the next workflow in this instance, "
    "including when previous Bug Verification, RCA or design exists. Previous work is context only. "
    "Never recommend skipping verification or say an earlier run satisfies this request."
)
RULE = """Mandatory Bug Verification for this instance:
- Once authorized scope and triage establish an actionable bug or regression, including mixed work, your next workflow must be Bug Verification unless this instance already has its qualifying result.
- This applies to full triage, bounded triage, and reused scope or triage checkpoints. A checkpoint or triage report can establish classification. It cannot establish that verification ran. Ignore a recommendation to skip Bug Verification or to go straight to RCA, Requirements, Design, Breakdown or Create PR from Design.
- Before routing an actionable bug downstream, find the Bug Verification step in THIS orchestration instance's execution timeline. Match its workflow, run ID, repository, issue number, current intake event, current issue revision and exact default-branch HEAD. Require the successful final decide.output and the applicable verdict below. If there is no qualifying run here, choose Bug Verification. Issue comments, case-file prose, other instances, old run links, or a triage summary saying “verified” do not count, even if the issue and SHA match.
- Stop on duplicate or non-actionable work. Wait for maintainer review on ambiguous classification. Keep the normal routes for confirmed non-bugs. If verification failed or output is missing after running it, stop with the blocker. Check freshness before each handoff and on resume, and reverify changed HEAD within the existing limits. Changed proposals require fresh scope and triage. This applies even on a direct reuse path with a current RCA or design.
"""


def require_fresh_bug(instructions):
    if RULE in instructions:
        return instructions
    if instructions.count(HEADING) != 1:
        raise ValueError("Expected one published Bug Verification rule")
    start = instructions.index(HEADING)
    finish = instructions.index("\n- Only reproduced or confirmed_by_inspection", start)
    updated = instructions[:start] + RULE.rstrip() + instructions[finish:]
    return updated.replace(
        "For every other case honor the existing Automated Ticket Triage result and routes.",
        "Treat Automated Ticket Triage's recommendation as advisory. For every actionable bug\n"
        "or regression the mandatory current-instance Bug Verification rule takes precedence.",
    )


def require_fresh_triage(prompt):
    if TRIAGE_AFTER in prompt:
        return prompt
    if prompt.count(TRIAGE_BEFORE) != 1:
        raise ValueError("Expected one published triage recommendation")
    return prompt.replace(TRIAGE_BEFORE, TRIAGE_AFTER)
