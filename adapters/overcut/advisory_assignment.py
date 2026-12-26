"""Add the configured maintainer without replacing other assignees."""


def assign_maintainer(get, target, number, maintainer, output):
    path = "/issues/" + str(int(number))

    def assigned(item):
        return any(user["id"] == target["owner"] and user["login"] == maintainer
                   for user in item["assignees"])

    try:
        item = get(path)
        if assigned(item):
            status = "present"
        else:
            updated = get(path + "/assignees", "POST", {"assignees": [maintainer]})
            status = "added" if assigned(updated) else "unconfirmed"
    except (OSError, KeyError, TypeError, ValueError):
        status = "unconfirmed"
    if output is not None:
        output["assignment"] = status
