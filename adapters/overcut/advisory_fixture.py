"""Synthetic integration exercise. Only injected fake GitHub responses are used."""


def exercise(advance, plan, intake, fake, repo, rid):
    stamp = "2026-01-02T00:00:00Z"
    env = dict(TARGET=repo, TARGET_ID=rid, OWNER_ID="2", SINCE=stamp,
               GHSA=fake, ACTION="reported", REPO=repo, RID=rid)
    comment = dict(id=123, user=dict(id=2, type="User"), body="/advisory-intake",
                   created_at=stamp, updated_at=stamp)

    def get(path):
        if not path:
            return dict(full_name=env["TARGET"], id=int(rid), private=False, archived=False)
        if "state=triage" in path:
            return [{"ghsa_id": fake}]
        if "state=draft" in path:
            return []
        if "/comments?" in path:
            return [comment, dict(comment, id=124, user=dict(id=3, type="User"))]
        if path == "/security-advisories/" + fake:
            return dict(ghsa_id=fake, state="triage", submission=dict(accepted=False))
        raise ValueError("Unexpected read")

    auto = intake(dict(env, MODE="reported"), get)["cases"]
    manual = intake(dict(env, MODE="scheduled"), get)["cases"]
    if len(auto) != 1 or len(manual) != 1 or auto[0]["case"] != manual[0]["case"] or manual[0]["event"] != "comment-123":
        raise ValueError("Intake mismatch")

    def replay(results, release):
        history = []
        stage = "scope"
        for result in results.split():
            history.append(dict(stage=stage, result=result, head="a"*40, checks_passed_for="a"*40,
                                merged_head="a"*40, protections_satisfied=True,
                                version="1.2.3", contains_fix=True))
            stage = advance(plan, history, release_required=release)
        return stage

    path = "unclear confirmed updated draft requested regression-tested merged "
    ends = [replay("excluded posted closed", True), replay("unclear disproved posted closed", True),
            replay(path + "released updated published posted", True), replay(path + "exempt published posted", False)]
    if ends != ["declined", "declined", "complete", "complete"]:
        raise ValueError("Route mismatch")
    return dict(result="synthetic", entries=["reported", "owner-command"], routes=ends, writes=0)
