"""Run only with the target snapshot verified by the enclosing authorization gate."""


def assign_task(kind, target, maintainer, add):
    user = target.get("user") or {}
    opener = user.get("login")
    human_opener = (isinstance(opener, str) and opener.strip()
                    and user.get("type") != "Bot" and not opener.lower().endswith("[bot]"))
    login = opener if kind == "pr" and human_opener else maintainer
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
