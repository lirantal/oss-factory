"""Compare the compiled setup to the isolated, published probe. Read only."""
import json
import os
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_probe(ids):
    query = """query Probe($workflowId:String!, $runId:String!, $blockId:String!, $guardrailId:String!) {
      workflow(where:{id:$workflowId}) {currentVersionId projectId hasUnpublishedChanges}
      guardrail(where:{id:$guardrailId}) {workflows{id} projects{id}}
      workflowGuardrails(workflowId:$workflowId) {id keys slot scope blockId}
      block(where:{id:$blockId}) {id hasUnpublishedChanges secrets{id} currentVersion {
        id versionNumber definition {description priority steps{id name action params}}}}
      workflowRun(where:{id:$runId}) {workflowId workflowVersionId status result steps {
        stepId status result origin {blockId blockVersion guardrail{keys scope}}}}
    }"""
    variables = {key: ids[key] for key in ("workflowId", "runId", "blockId", "guardrailId")}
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
    ids = json.loads(Path(__file__).with_name("npm-canary.json").read_text())
    data = read_probe(ids)
    rule, = data["workflowGuardrails"]
    block = data["block"]
    version = block["currentVersion"]
    run = data["workflowRun"]
    guard = dict(keys=[plan["guardrail"]["key"]], scope="SelectedWorkflows")
    setup, check = [s for s in run["steps"] if s["stepId"] != "_preparation"]
    if (plan["target"] != "canary"
            or data["guardrail"] != dict(workflows=[dict(id=ids["workflowId"])], projects=[])
            or run["workflowId"] != ids["workflowId"]
            or run["workflowVersionId"] != ids["workflowVersionId"]
            or data["workflow"] != dict(currentVersionId=ids["workflowVersionId"],
                                        projectId=ids["projectId"], hasUnpublishedChanges=False)
            or rule != dict(guard, id=ids["guardrailId"], slot="OnStart", blockId=ids["blockId"])
            or block["secrets"] or block["hasUnpublishedChanges"]
            or version["id"] != ids["blockVersionId"]
            or version["definition"] != plan["block"]["definition"]
            or setup["origin"] != dict(blockId=ids["blockId"], blockVersion=version["versionNumber"],
                                       guardrail=guard)
            or check["stepId"] != "verify"
            or any(item["status"] != "Completed" or item["result"] != "Success"
                   for item in (run, setup, check))):
        raise ValueError("Published npm probe or successful run evidence differs from candidate")
    print("Verified published npm canary and later step result")
