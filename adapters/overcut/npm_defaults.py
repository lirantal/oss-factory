"""Render npm setup with Vault variable references only."""

CANARY = "https://fac-registry.invalid/npm/"


def render(policy, endpoint, *, canary=False):
    if endpoint != (CANARY if canary else None):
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
    name = "FaC npm defaults canary" if canary else "FaC Snyk Dependency Firewall"
    params = {"script": script if canary else SNYK_SETUP, "timeoutSeconds": 60}
    if canary:
        params["env"] = {"registry": CANARY}
    return {"block": {"name": name, "definition": {
        "description": "Set the npm user registry before workflow steps", "priority": 2,
        "steps": [{"id": step["key"], "name": "Configure npm user default",
                   "action": "script.run", "params": params}]}},
            "guardrail": {"name": name, "key": binding["key"] + ("-canary" if canary else ""),
                          "slot": "OnStart", "scope": "SelectedWorkflows" if canary else "SelectedProjects"}}


FIREWALL_SECRETS = ("SNYK_FIREWALL_TENANT_ID", "SNYK_FIREWALL_TOKEN")

# Keep the heredoc quoted. npm substitutes both names on each invocation.
SNYK_SETUP = r"""set -eu
umask 077
: "${HOME:?Missing runner home}"
: "${SNYK_FIREWALL_TOKEN:?Missing firewall token}"
case "${SNYK_FIREWALL_TENANT_ID:-}" in
  ''|*[!a-zA-Z0-9_-]*) echo 'Invalid firewall tenant' >&2; exit 1 ;;
esac
mkdir -p "$HOME"
config="$HOME/.npmrc"
if [ -L "$config" ] || { [ -e "$config" ] && [ ! -f "$config" ]; }; then
  echo 'Unsafe npm configuration path' >&2
  exit 1
fi
tmp=$(mktemp "$HOME/.fac-npm.XXXXXX")
trap 'rm -f "$tmp"' EXIT
if [ -f "$config" ]; then
  awk '!/^[[:space:]]*(registry|always-auth)[[:space:]]*=/ &&
       !/^[[:space:]]*\/\/api\.snyk\.io\/hidden\/tenants\/[^/]+\/registry\/npm_portable\/:_authToken[[:space:]]*=/' "$config" > "$tmp"
fi
cat >> "$tmp" <<'NPMRC'
registry=https://api.snyk.io/hidden/tenants/${SNYK_FIREWALL_TENANT_ID}/registry/npm_portable/
//api.snyk.io/hidden/tenants/${SNYK_FIREWALL_TENANT_ID}/registry/npm_portable/:_authToken=${SNYK_FIREWALL_TOKEN}
always-auth=true
NPMRC
mv -f "$tmp" "$config"
if command -v npm >/dev/null 2>&1; then
  # npm 10 protects tenant URLs. Check interpolation with a non-sensitive ID.
  actual=$(cd "$HOME" && SNYK_FIREWALL_TENANT_ID=fac-check npm --no-update-notifier config get registry 2>/dev/null)
  if [ "$actual" != "https://api.snyk.io/hidden/tenants/fac-check/registry/npm_portable/" ]; then
    echo 'Runner npm default did not take effect' >&2
    exit 1
  fi
fi
echo 'Configured npm for Snyk Dependency Firewall'
"""
