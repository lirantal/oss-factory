"""Run only with the target snapshot verified by the enclosing authorization gate."""


def assign_task(kind, target, maintainer, add):
    opener = (target.get("user") or {}).get("login")
    login = opener if kind == "pr" and opener else maintainer
    if not isinstance(login, str) or not login.strip():
        raise ValueError("Invalid assignment identity")

    def present(item):
        return any(user["login"].casefold() == login.casefold() for user in item["assignees"])

    if present(target):
        return "already-assigned"
    result = add({"assignees": [login]})
    if result["number"] != target["number"] or not present(result):
        raise ValueError("GitHub did not confirm assignment")
    return "assigned"
