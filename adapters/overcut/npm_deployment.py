"""Project guardrail readback. Never trigger a production workflow."""
import json
from pathlib import Path

from fac_plan import digest
from npm_probe import query_data as query, verify

HERE = Path(__file__).resolve().parent


def snapshot(plan, inventory, record):
    """Project only stable keys and the observation date into Explorer."""
    if (record["scope"] != plan["guardrail"]
            or record["blockDigest"] != digest(plan["block"])
            or record["librarySecrets"] != plan["librarySecrets"]):
        raise ValueError("Published npm policy differs from candidate")
    covered = [key for key in plan["workflows"]
               if record["workers"].get(key) == inventory[key]["sourceId"]]
    return {"verified": record["verified"], "workflows": covered}


def check_project(plan):
    record = json.loads((HERE / "npm-deployment.json").read_text())
    inventory = json.loads((HERE / "index.json").read_text())["workflows"]
    status = snapshot(plan, inventory, record)
    if status["workflows"] != sorted(inventory):
        raise ValueError("Unverified npm workflow bindings")
    verify(plan)
    probe = json.loads((HERE / "snyk-probe.json").read_text())
    project, = plan["guardrail"]["projectIds"]
    live = query("""query Coverage($project:String!, $guard:String!) {
      guardrail(where:{id:$guard}) {
        name key scope slot projects{id} workflows{id} block{id currentVersionId}
      }
      projectSecrets(projectId:$project){name}
      workflows(where:{projectId:{equals:$project}},take:100){id active}
    }""", {"project": project, "guard": record["guardrailId"]})
    guard = live["guardrail"]
    if (guard["projects"] != [{"id": project}] or guard["workflows"]
            or any(guard[k] != plan["guardrail"][k] for k in ("name", "key", "scope", "slot"))
            or guard["block"] != {"id": probe["blockId"], "currentVersionId": probe["blockVersionId"]}
            or record["blockVersionId"] != probe["blockVersionId"]
            or any(row["name"] in plan["librarySecrets"] for row in live["projectSecrets"])
            or len(live["workflows"]) >= 100
            or sorted(row["id"] for row in live["workflows"] if row["active"])
            != sorted(record["workers"].values())):
        raise ValueError("Unexpected npm project scope, block version, secret override or active inventory")

    rule = {"id": record["guardrailId"], "blockId": probe["blockId"],
            "keys": [guard["key"]], "slot": guard["slot"], "scope": guard["scope"],
            "priority": plan["block"]["definition"]["priority"]}
    for start in range(0, len(inventory), 8):
        keys = sorted(inventory)[start:start + 8]
        fields = [f'w{i}:workflowGuardrails(workflowId:$id{i}){{id blockId keys slot scope priority}}'
                  for i in range(len(keys))]
        params = {f"id{i}": inventory[key]["sourceId"] for i, key in enumerate(keys)}
        types = ", ".join(f"${key}:String!" for key in params)
        batch = query(f"query Workers({types}){{{' '.join(fields)}}}", params)
        for i, key in enumerate(keys):
            if batch[f"w{i}"] != [rule]:
                raise ValueError(f"Unexpected effective guardrails on {key}")
    print(f"Verified project npm guardrail on {len(inventory)} workflows")
