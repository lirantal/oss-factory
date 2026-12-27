"""Expose only the current instance's bounded advisory case to its assessor."""
import sys


TOOL = "read_advisory_intake_case"
SCHEMA = {"name": TOOL, "description": "Read the current private intake case.",
          "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}


def reply(request, env):
    method = request.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "serverInfo": {"name": "private-advisory-intake", "version": "1.0.0"}}
    if method == "tools/list":
        return {"tools": [SCHEMA]}
    if method == "ping":
        return {}
    if method != "tools/call":
        raise ValueError("Unsupported method")
    params = request["params"]
    if params.get("name") != TOOL or params.get("arguments", {}) != {} or not intake_token_absent(env):
        raise ValueError("Invalid intake tool call")
    current = intake_read(ADVISORY_INTAKE_PACKET, env)
    if current["status"] != "ready":
        raise ValueError("No ready intake case")
    visible = {"id": current["readerId"], "evidence": json.loads(current["packet"])}
    return {"content": [{"type": "text", "text": json.dumps(visible, ensure_ascii=True)}]}


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or "id" not in request:
                continue
            response = {"jsonrpc": "2.0", "id": request["id"]}
            try:
                response["result"] = reply(request, os.environ)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                response["error"] = {"code": -32000, "message": "Private intake case unavailable"}
            print(json.dumps(response), flush=True)
        except ValueError:
            continue
