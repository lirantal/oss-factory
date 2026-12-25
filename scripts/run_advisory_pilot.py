"""Send a fixed synthetic event to the OSS Maintainer Factory pilot. Never contact GitHub."""
import json
import os
import re
import urllib.request as http


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    client = http.build_opener(NoRedirect)
    query = '{customEvent(id:"cmy1yxup500egce6880rynyek"){name webhookUrl projects{id}}}'
    req = http.Request("https://server.overcut.ai/graphql", json.dumps({"query": query}).encode(),
                       {"Content-Type": "application/json",
                        "Authorization": "Bearer " + os.environ["OVERCUT_API_TOKEN"]})
    with client.open(req, timeout=15) as response:
        event = json.load(response)["data"]["customEvent"]
    if (event["name"] != "github_advisory_reported_v1" or
            event["projects"] != [{"id": "cmw9m5t5h00ep3s4azldg5b48"}] or
            not re.fullmatch(r"https://workflow-dispatcher\.overcut\.ai/trigger-event/[\w.~:-]+", event["webhookUrl"])):
        raise ValueError("Unexpected event binding")
    body = dict(action="reported", fac_test="fixture-v1",
                repository=dict(full_name="lirantal/daloradius", id=34941695),
                repository_advisory=dict(ghsa_id="GHSA-2345-6789-cfgh"))
    request = http.Request(event["webhookUrl"], json.dumps(body).encode(), {"Content-Type": "application/json"})
    with client.open(request, timeout=15) as response:
        if response.status != 202 or not json.load(response).get("success"):
            raise ValueError("Delivery failed")
    print("Synthetic event accepted. Verify completion in Advisory Intake · Synthetic Test.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Pilot delivery failed. Check the Overcut token and dedicated event binding.")
