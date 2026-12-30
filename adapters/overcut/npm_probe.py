"""Compare the compiled setup to the isolated, published probe. Read only."""
import json
import os
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_probe(ids):
    query = """query Probe($workflowId:String!, $runId:String!, $blockId:String!, $guardrailId:String!, $checkRun:Boolean!) {
      workflow(where:{id:$workflowId}) {currentVersionId projectId hasUnpublishedChanges}
      guardrail(where:{id:$guardrailId}) {workflows{id} projects{id}}
      workflowGuardrails(workflowId:$workflowId) {id keys slot scope blockId}
      block(where:{id:$blockId}) {id hasUnpublishedChanges secrets{name availableForAllExecutions} currentVersion {
        id versionNumber definition {description priority steps{id name action params}}}}
      workflowRun(where:{id:$runId}) @include(if:$checkRun) {workflowId workflowVersionId status result steps {
        stepId status result origin {blockId blockVersion guardrail{keys scope}}}}
    }"""
    variables = {key: ids[key] for key in ("workflowId", "blockId", "guardrailId")}
    variables.update(runId=ids.get("runId", ""), checkRun="runId" in ids)
    return query_data(query, variables)


def query_data(query, variables):
    request = Request("https://server.overcut.ai/graphql",
                      json.dumps(dict(query=query, variables=variables)).encode(),
                      {"Authorization": "Bearer " + os.environ["OVERCUT_API_TOKEN"],
                       "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError("Probe readback incomplete")
    return result["data"]


def verify(plan):
    synthetic = plan["target"] == "canary"
    filename = "npm-canary.json" if synthetic else "snyk-probe.json"
    ids = json.loads(Path(__file__).with_name(filename).read_text())
    data = read_probe(ids)
    rule, = data["workflowGuardrails"]
    block = data["block"]
    version = block["currentVersion"]
    guard = dict(keys=[ids.get("key", plan["guardrail"]["key"])], scope="SelectedWorkflows")
    if (data["guardrail"] != dict(workflows=[dict(id=ids["workflowId"])], projects=[])
            or data["workflow"] != dict(currentVersionId=ids["workflowVersionId"],
                                        projectId=ids["projectId"], hasUnpublishedChanges=False)
            or rule != dict(guard, id=ids["guardrailId"], slot="OnStart", blockId=ids["blockId"])
            or sorted(row["name"] for row in block["secrets"]) != sorted(plan.get("librarySecrets", []))
            or any(row["availableForAllExecutions"] for row in block["secrets"])
            or block["hasUnpublishedChanges"]
            or version["id"] != ids["blockVersionId"]
            or version["definition"] != plan["block"]["definition"]):
        raise ValueError("Published npm probe differs from candidate")
    if "runId" not in ids:
        print("Verified isolated binding only. No authenticated download evidence.")
        return
    check_run(data["workflowRun"], ids, version, guard)
    if "lockedInstall" in ids:
        locked = dict(ids, **ids["lockedInstall"])
        check_run(read_probe(locked)["workflowRun"], locked, version, guard)
    print("Verified published npm canary and later step results")


def check_run(run, ids, version, guard):
    setup, check = [s for s in run["steps"] if s["stepId"] != "_preparation"]
    if (run["workflowId"] != ids["workflowId"]
            or run["workflowVersionId"] != ids["workflowVersionId"]
            or setup["origin"] != dict(blockId=ids["blockId"], blockVersion=version["versionNumber"],
                                       guardrail=guard)
            or check["stepId"] != "verify"
            or any(item["status"] != "Completed" or item["result"] != "Success"
                   for item in (run, setup, check))):
        raise ValueError("Published npm probe or successful run evidence differs from candidate")
