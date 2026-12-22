"""Bind field ownership to the indexed target without accepting policy from a sync bundle."""
import re

from fac_ownership import Ownership, pointer, read
from review import PATH, PROJECT
from review_phase import ISSUE, MERGE, READY

SLOTS = {ISSUE: ("pass", "clean"), READY: ("pass", "pushed", "patch", "clean", "report"),
         MERGE: ("pass", "patch", "clean")}


def resources(adapter, spec, index):
    rows = {("export", kind, key): read(adapter / row["file"])
            for kind in ("workflows", "orchestrations", "agents") for key, row in index[kind].items()}
    for surface, data in (("manifest", spec), ("index", index)):
        for kind in ("workflows", "orchestrations", "agents"):
            rows.update({(surface, kind, key): row for key, row in data[kind].items()})
    return rows


def load(adapter, spec, index):
    policy = read(adapter / "field-ownership.json")
    register = read(adapter / "review-ownership.json")
    if (not isinstance(policy, dict) or not isinstance(register, dict)
            or set(register) != {"formatVersion", "projectId", "parents"}
            or set(policy) != {"formatVersion", "projectId", "default", "fields"}
            or any(type(data["formatVersion"]) is not int or data["formatVersion"] != 1
                   for data in (policy, register))
            or policy["default"] != "observed" or policy["projectId"] != PROJECT
            or policy["projectId"] != register["projectId"] or set(register["parents"]) != set(SLOTS)):
        raise ValueError("Invalid ownership format, target or parent set")
    for kind in ("workflows", "orchestrations", "agents"):
        ids = set()
        for key, row in index[kind].items():
            if (not isinstance(row, dict) or not re.fullmatch("[a-z0-9-]+", key) or row["file"] != f"{kind}/{key}.json"
                    or not isinstance(row["sourceId"], str) or not row["sourceId"] or row["sourceId"] in ids):
                raise ValueError("Invalid or ambiguous ownership binding")
            ids.add(row["sourceId"])
    slots = {}
    for key, names in SLOTS.items():
        parent = register["parents"][key]
        if (not isinstance(parent, dict) or set(parent) != {"sourceId", "publishedVersionId", "sha256", "slots"}
                or not isinstance(parent["slots"], list) or not parent["publishedVersionId"]
                or not re.fullmatch("[0-9a-f]{64}", parent["sha256"])):
            raise ValueError("Invalid Review ownership record")
        pins = parent["slots"]
        if (parent["sourceId"] != index["orchestrations"][key]["sourceId"]
                or [pin["slot"] for pin in pins] != list(names)):
            raise ValueError("Review ownership binding mismatch")
        end = 0
        for pin in pins:
            if (set(pin) != {"slot", "start", "end", "sha256"}
                    or type(pin["start"]) is not int or type(pin["end"]) is not int
                    or not end <= pin["start"] < pin["end"] or not re.fullmatch("[0-9a-f]{64}", pin["sha256"])):
                raise ValueError("Invalid or overlapping Review ranges")
            end = pin["end"]
        slots[(("export", "orchestrations", key), pointer(PATH))] = {p["slot"]: p for p in pins}
    return Ownership(policy["fields"], resources(adapter, spec, index), slots)
