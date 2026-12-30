"""Render only credential-free npm registry defaults. No network access."""
import re
from urllib.parse import urlsplit

CANARY = "https://fac-registry.invalid/npm/"


def registry_url(value):
    # Keep userinfo, query tokens, shell syntax and configuration interpolation out.
    if not re.fullmatch(r"https://[a-z0-9.-]+(?::[0-9]+)?(?:/[a-zA-Z0-9._~-]+)*/?", value):
        raise ValueError("Expected a credential-free HTTPS registry URL")
    url = urlsplit(value)
    if (not url.hostname or url.port == 0 or any(label in ("", ".", "..")
            for label in url.hostname.split(".")) or set(url.path.split("/")) & {".", ".."}):
        raise ValueError("Invalid registry host or path")
    return value.rstrip("/") + "/"


def render(policy, endpoint, *, canary=False):
    registry = registry_url(endpoint)
    if canary != (registry == CANARY) or (not canary and urlsplit(registry).hostname.endswith(".invalid")):
        raise ValueError("Registry and release target disagree")
    binding, = policy["bindings"]
    step, = policy["groups"][binding["group"]]["steps"]
    script = r"""set -eu
umask 077
: "${HOME:?Missing runner home}"
mkdir -p "$HOME"
config="$HOME/.npmrc"
if [ -L "$config" ] || { [ -e "$config" ] && [ ! -f "$config" ]; }; then
  echo 'Unsafe npm configuration path' >&2
  exit 1
fi
tmp=$(mktemp "$HOME/.fac-npm.XXXXXX")
trap 'rm -f "$tmp"' EXIT
if [ -f "$config" ]; then
  # Preserve scoped registries and unrelated settings without printing them.
  awk '!/^[[:space:]]*registry[[:space:]]*=/' "$config" > "$tmp"
fi
printf 'registry=%s\n' "$registry" >> "$tmp"
mv -f "$tmp" "$config"
if command -v npm >/dev/null 2>&1; then
  actual=$(cd "$HOME" && npm config get registry 2>/dev/null)
  if [ "$actual" != "$registry" ]; then
    echo 'Runner npm default did not take effect' >&2
    exit 1
  fi
fi
echo 'Configured npm user default'
"""
    name = "FaC npm defaults" + (" canary" if canary else "")
    return {"block": {"name": name, "definition": {
        "description": "Set the npm user registry before workflow steps", "priority": 2,
        "steps": [{"id": step["key"], "name": "Configure npm user default",
                   "action": "script.run", "params": {"script": script, "timeoutSeconds": 60,
                                                      "env": {"registry": registry}}}]}},
            "guardrail": {"name": name, "key": binding["key"] + ("-canary" if canary else ""),
                          "slot": "OnStart", "scope": "SelectedWorkflows" if canary else "SelectedProjects"}}
