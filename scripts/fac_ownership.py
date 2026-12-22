"""Resolve reviewed field claims and reject changes before snapshot sync writes anything."""
import hashlib
import json
import re

from fac_plan import digest

MODES = ("observed", "shadow", "managed", "external")
PROTECTED = ("managed", "external")


def read(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result

    def invalid(_):
        raise ValueError("Non-finite JSON number")

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=invalid)


def pointer(path):
    # Lists are owned as units. Positional claims could move to another step on reorder.
    if not isinstance(path, str) or not path.startswith("/") or re.search(r"~(?![01])", path):
        raise ValueError("Invalid ownership pointer")
    parts = tuple(p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/"))
    if not all(parts):
        raise ValueError("Empty ownership path component")
    return parts


def lookup(document, parts):
    for part in parts:
        if not isinstance(document, dict) or part not in document:
            raise ValueError("Missing ownership path or traversal through a scalar or array")
        document = document[part]
    return document


def pinned(text, slot):
    """A protected substring must remain unique at its reviewed Unicode offsets."""
    start, end = slot["start"], slot["end"]
    if not isinstance(text, str) or not 0 <= start < end <= len(text):
        return False
    value = text[start:end]
    return (hashlib.sha256(value.encode()).hexdigest() == slot["sha256"]
            and text.find(value) == start == text.rfind(value))


class Ownership:
    def __init__(self, fields, resources, slots):
        """Resources are keyed by (surface, section, stable key). Slot pins come from the adapter."""
        if not isinstance(fields, list):
            raise ValueError("Expected an ownership rule list")
        self.protected = []
        self.slot_modes = {}
        claimed = {}
        for rule in fields:
            base = {"surface", "section", "key", "path"}
            if not isinstance(rule, dict) or set(rule) not in (base | {"mode"}, base | {"slots"}):
                raise ValueError("Invalid field ownership rule")
            resource = (rule["surface"], rule["section"], rule["key"])
            if not all(isinstance(v, str) for v in resource) or resource not in resources:
                raise ValueError("Unbound ownership resource")
            parts = pointer(rule["path"])
            paths = claimed.setdefault(resource, [])
            if any(p[:len(parts)] == parts or parts[:len(p)] == p for p in paths):
                raise ValueError("Overlapping field ownership")
            paths.append(parts)
            value = lookup(resources[resource], parts)
            label = "/".join(resource) + rule["path"]
            binding = (resource, parts)
            if "mode" in rule:
                mode = rule["mode"]
                if mode not in MODES:
                    raise ValueError("Unknown ownership mode")
                if binding in slots:
                    self.slot_modes[binding] = dict.fromkeys(slots[binding], mode)
                if mode in PROTECTED:
                    self.protected.append((resource, parts, label, mode, digest(value), None))
                continue
            if binding not in slots or not isinstance(rule["slots"], dict):
                raise ValueError("Unbound ownership slots")
            pins = slots[binding]
            modes = rule["slots"]
            if set(modes) != set(pins) or not all(m in ("observed", "shadow", "managed") for m in modes.values()):
                raise ValueError("Incomplete or invalid slot ownership")
            self.slot_modes[binding] = modes
            for name, mode in modes.items():
                if mode == "managed":
                    if not pinned(value, pins[name]):
                        raise ValueError(f"Stale managed slot {label}#{name}")
                    self.protected.append((resource, parts, label + "#" + name, mode, None, pins[name]))
        if self.slot_modes.keys() != slots.keys():
            raise ValueError("Missing required slot ownership")

    def enforce(self, proposed):
        """Check replacements against the original register, including deletions and type changes."""
        for resource, parts, label, mode, expected, pin in self.protected:
            try:
                value = lookup(proposed[resource], parts)
                same = pinned(value, pin) if pin else digest(value) == expected
            except (KeyError, ValueError):
                same = False
            if not same:
                raise ValueError(f"Snapshot sync refused change to {mode} field {label}")
