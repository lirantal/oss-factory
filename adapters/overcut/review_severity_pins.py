"""Read the exact version operands in the two reviewed scripts. Never execute them."""
from fac_ownership import read
from fac_plan import digest
from review_impact import PINS
from review_phase import MERGE, READY, REVIEW, FIX

VERIFY, FORK = "verify-ci", "deliver-fork-fix"
SCOPE, REPAIR = "assess-repository-scope", "fix-ci-failures"


def sites(ids):
    """Match the surrounding operation and producer as well as the version operand."""
    callers = {key: f'"{ids[key]}": (@, "{key}-authorized")' for key in (READY, MERGE)}
    return {
        VERIFY: {
            **callers,
            SCOPE: 'decision=output(reader,scope,"@","decide")',
            VERIFY: 'last=output(reader,parent,"@","verify")',
            FORK: 'd=output(reader,parent,"@","deliver")',
            FIX: 'd=output(reader,parent,"@" if kind==FIX else',
            REPAIR: 'if kind==FIX else "@","deliver-fix")',
        },
        FORK: {
            **callers,
            FIX: f"'{ids[FORK]}','{ids[FIX]}','@','deliver-fix')",
            REPAIR: f'producer, version = "{ids[REPAIR]}", "@"',
            VERIFY: 'gate["version"]=="@" and gate["status"]=="Completed"',
        },
    }


def rollover_sites(ids, second=False):
    """Match the alternate operands while older production receipts drain."""
    first_verify = '"14", "15", "@' if second else '"14", "@'
    first_fork = '"17", "18", "@' if second else '"17", "@'
    first_fix = '"10", "11", "@' if second else '"10", "@'
    fix = "'10', '11', '@'" if second else "'10', '@'"
    return {
        VERIFY: {
            SCOPE: 'decision=output(reader,scope,("10", "@"),"decide")',
            VERIFY: f'last=output(reader,parent,({first_verify}"),"verify")',
            FORK: f'd=output(reader,parent,({first_fork}"),"deliver")',
            FIX: f'd=output(reader,parent,({first_fix}") if kind==FIX else',
        },
        FORK: {
            FIX: f"'{ids[FORK]}','{ids[FIX]}',({fix}),'deliver-fix')",
            VERIFY: f'gate["version"] in ({first_verify}") and gate["status"]=="Completed"',
        },
    }


def rebind(scripts, ids, before, after):
    """Render the reviewed version changes in memory. Leave every non-version byte intact."""
    if set(before) != set(after) or any(type(n) is not int or n < 1 for n in after.values()):
        raise ValueError("Incomplete version set")
    result = {}
    for consumer, checks in sites(ids).items():
        script = scripts[consumer]
        if set(checks) != set(PINS[consumer]):
            raise ValueError("Unaccounted dependency")
        for key, pattern in checks.items():
            alternatives = {pattern, *(rollover_sites(ids, second).get(consumer, {}).get(key)
                                       for second in (False, True))}
            matches = [item for item in alternatives if item
                       for _ in range(script.count(item.replace("@", str(before[key]))))]
            if len(matches) != 1:
                raise ValueError("Missing or ambiguous version operand")
            pattern = matches[0]
            old = pattern.replace("@", str(before[key]))
            script = script.replace(old, pattern.replace("@", str(after[key])))
        result[consumer] = script
    return result


def qualify(root, index):
    adapter = root / "adapters/overcut"
    receipt = read(adapter / "review-severity-observation.json")
    rows = receipt["versions"]
    expected = {REVIEW} | set().union(*PINS.values())
    if set(rows) != expected:
        raise ValueError("Incomplete version evidence")
    scripts, ids, numbers = {}, {}, {}
    for key, row in rows.items():
        binding = index["orchestrations" if key in (READY, MERGE) else "workflows"][key]
        doc = read(adapter / binding["file"])
        if (binding["publishedVersionId"] != row["publishedVersionId"]
                or digest(doc) != row["payload"] or binding["sourceId"] != row["sourceId"]):
            raise ValueError("Requalify changed publication evidence")
        numbers[key] = row["number"]
        ids[key] = binding["sourceId"]
        if key in PINS:
            step, = doc["workflow"]["definition"]["steps"]
            scripts[key] = step["params"]["script"]
    # rebind verifies the registered versions occur at the reviewed script operands.
    rebind(scripts, ids, numbers, numbers)
    # For a release of Ready, the fixer and both consumers, recheck these sites. Code Review is checked
    # by workflow ID in fork delivery, without an embedded version operand.
    changed = {READY, FIX, VERIFY, FORK}
    return dict(asOf=receipt["asOf"], evidence="historical", versions=numbers,
                recheck={c: sorted(changed.intersection(pins)) for c, pins in PINS.items()},
                selfCheck=VERIFY, mutualChecks=[VERIFY, FORK], deployable=False)
