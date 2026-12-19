"""Proposed deterministic checks. Offline only, with trusted inputs assumed."""

old, new = "a" * 40, "b" * 40


def patch_allowed(authorized, checkout, metadata):
    return bool(
        metadata
        and metadata["open"]
        and metadata["target"] == authorized["target"]
        and authorized["head"] == checkout == metadata["head"]
    )


def scan_allowed(expected, provider, target):
    return (
        expected["repo"] == "lirantal/paperlens"
        and expected["base"] == "main"
        and expected == provider
        and expected == target
        and expected["number"] > 0
        and expected["mode"] in ("detection", "verification")
        and expected["merged"] == (expected["mode"] == "detection")
    )


def reconcile(merge, receipts, active):
    # A matching result must come from trusted scanner history.
    same = [v for v in receipts if v["source"] == merge]
    if len(same) > 1:
        return "inspect"
    if same:
        return "done" if same[0]["status"] == "completed" else "inspect"
    return "wait" if active else "missing"


a = dict(target=("demo/project", 23), head=old)
m = dict(a, open=True)
assert patch_allowed(a, old, m)
for bad in (
    None,
    dict(m, open=False),
    dict(m, target=("demo/project", 24)),
    dict(m, head=new),
):
    assert not patch_allowed(a, old, bad)
assert not patch_allowed(a, new, dict(m, head=new))
for mode in ["detection", "verification"]:
    e = dict(
        repo="lirantal/paperlens",
        number=23,
        base="main",
        revision=new,
        mode=mode,
        merged=mode == "detection",
    )
    assert scan_allowed(e, e, e)
    for change in [
        dict(base="dev"),
        dict(repo="demo/project"),
        dict(number=7),
        dict(revision=old),
        dict(merged=not e["merged"]),
        dict(mode="unknown"),
    ]:
        other = dict(e, **change)
        assert not scan_allowed(e, e, other)
        assert not scan_allowed(e, other, e)
key = ("lirantal/paperlens", 23, new)
receipt = dict(source=key, status="completed")
assert reconcile(key, [], True) == "wait"
assert reconcile(key, [], False) == "missing"
assert (
    reconcile(key, [dict(receipt, source=("lirantal/paperlens", 23, old))], False)
    == "missing"
)
assert reconcile(key, [receipt], False) == "done"
assert reconcile(key, [receipt, receipt], False) == "inspect"
assert reconcile(key, [dict(receipt, status="failed")], False) == "inspect"
print("38 offline boundary assertions passed. No dispatch or receipts created.")
