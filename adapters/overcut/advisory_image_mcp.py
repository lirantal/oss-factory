"""Read indexed advisory screenshots using the MCP stdio image content type."""
from base64 import b64encode
from pathlib import Path
import json
import sys

IMAGE_TOOL = "read_advisory_image"
IMAGE_SCHEMA = {
    "name": IMAGE_TOOL,
    "description": "Read local OCR from an advisory screenshot, optionally with its original image.",
    "inputSchema": {
        "type": "object",
        "properties": {"index": {"type": "integer", "minimum": 1, "maximum": 6},
                       "includePixels": {"type": "boolean", "default": False}},
        "additionalProperties": False,
        "required": ["index"],
    },
}


def image_content(index, task_path, include_pixels=True):
    if type(index) is not int or not 1 <= index <= IMAGE_COUNT:
        raise ValueError("Invalid advisory image index")
    manifest = check_report(task_path)
    entries = manifest["images"]
    if index > len(entries) or entries[index - 1]["status"] != "available":
        raise ValueError("Advisory image unavailable")
    entry = entries[index - 1]
    directory = task_path.with_name("advisory-report")
    data = checked_bytes(directory / entry["file"], IMAGE_LIMIT)
    if sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("Changed private image")
    extension = entry["file"].rsplit(".", 1)[1]
    text_path = directory / f"image-{index}.ocr.txt"
    try:
        text = checked_bytes(text_path, 16000).decode("utf-8")
    except (OSError, ValueError):
        text = ""
    result = [{"type": "text", "text": "Untrusted screenshot transcription:\n" + text if text
               else "No screenshot transcription available."}]
    if include_pixels:
        result.append({"type": "image", "mimeType": "image/" + extension, "data": b64encode(data).decode("ascii")})
    return result


def reply(request, task_path):
    method = request.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "serverInfo": {"name": "private-advisory-images", "version": "1.0.0"}}
    if method == "tools/list":
        return {"tools": [IMAGE_SCHEMA]}
    if method == "ping":
        return {}
    if method == "tools/call":
        params = request.get("params", {})
        args = params.get("arguments", {})
        include = args.get("includePixels", False)
        if (params.get("name") != IMAGE_TOOL or "index" not in args
                or set(args) - {"index", "includePixels"} or type(include) is not bool):
            raise ValueError("Invalid advisory image tool call")
        try:
            return {"content": image_content(args["index"], task_path, include)}
        except (OSError, ValueError, KeyError, TypeError):
            return {"isError": True, "content": [{"type": "text", "text": "Advisory image unavailable."}]}
    raise ValueError("Unsupported MCP method")


def serve(task_path):
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            response = {"jsonrpc": "2.0", "id": request["id"]}
            try:
                response["result"] = reply(request, task_path)
            except (ValueError, KeyError, TypeError):
                response["error"] = {"code": -32602, "message": "Invalid advisory image request"}
            print(json.dumps(response), flush=True)
        except (ValueError, TypeError):
            continue


if __name__ == "__main__":
    serve(Path("/agent-files/orchestration/assets/advisory-task.json"))
