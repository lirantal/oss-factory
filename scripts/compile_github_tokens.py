"""Prepare GitHub token creation forms and repository checklists without credentials or network."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from environment import build
from fac_github_tokens import resolve
from fac_ownership import read


def summary(plan):
    lines = ["# GitHub token provisioning", "",
             "Offline requirements only. Confirm account, expiry and grants before creating a token.",
             "Store the value directly in the secret manager under the specified key.", ""]
    if not any(t.get("selectedRepositories") for t in plan["tokens"].values()):
        return "# GitHub token provisioning\n\nNo opted-in repositories. Skip all token creation.\n"
    for token in plan["tokens"].values():
        lines += [f"## `{token['key']}` · {token['type']} PAT", ""]
        if token.get("mode") == "shadow":
            lines += ["Proposed consumer: " + ", ".join(token["workflows"]) + ". "
                      "Keep the token unbound while the candidate has both scripts and an agent step.",
                      "Overcut also injects attached workflow secrets into agent terminals.", ""]
        else:
            lines += ["Attach only to " + ", ".join(token["workflows"]) + ".", ""]
        if token["type"] == "classic":
            lines += ["[Open classic PAT settings](https://github.com/settings/tokens). "
                      "Select only `public_repo`. This covers all accessible public repositories, "
                      "including contributor forks. It cannot be restricted to the list above.", ""]
        elif token["selectedRepositories"]:
            lines += [f"[Open prefilled form]({token['form']}) · resource owner `{plan['resourceOwner']}`",
                      "", "Manually choose **Only select repositories** and check exactly these entries.", ""]
            lines += [f"- [ ] `{repo}`" for repo in token["selectedRepositories"]]
            lines += ["", "Confirm repository permissions. Write includes read.", ""]
            lines += [f"- [ ] `{key}` · {level}" for key, level in token["permissions"].items()]
            lines.append("")
    return "\n".join(lines)


def report(root, check=False):
    _, graph, bindings = build(root)
    plan = resolve(root, read(root / "spec/factory.json"), graph, bindings["credentialNames"])
    files = {"requirements.json": encode(plan), "summary.md": summary(plan)}
    return local_report(root, "github-tokens", plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        report(ROOT, args.verify)
        print("GitHub token profiles · see fac-out/github-tokens/summary.md")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
