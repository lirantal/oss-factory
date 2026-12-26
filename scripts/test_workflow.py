"""Offline conformance checks for the first portable workflow and its two callers."""
from copy import deepcopy
import unittest

from compile_workflow import ROOT, report
from fac_ownership import read
from fac_workflow import CALLERS, ROLE, WORKER, resolve
from overcut_projection import ordered_steps
from review_compare import differences
from review_standalone import build as standalone, encode
from review_transfer import Mirror
from triage_workflow import BASE, BINDINGS, build


class Workflow(unittest.TestCase):
    def setUp(self):
        self.spec, self.model, self.prompt = [read(ROOT / "spec" / name) for name in
                                            ("factory.json", "workflows.json", "triage-prompt.json")]

    def test_complete_export_and_prompt(self):
        candidate, plan, graph = build(ROOT)
        saved = ROOT / "adapters/overcut/workflows/automated-ticket-triage.json"
        self.assertEqual(encode(candidate).encode(), saved.read_bytes())
        self.assertEqual(plan["candidateSha256"], plan["baselineSha256"])
        self.assertFalse(plan["deployable"])
        self.assertEqual(plan["paths"], [])
        self.assertEqual(plan["affected"], [])
        self.assertEqual(plan["credentials"], [])
        self.assertEqual(set(plan["callers"]), set(CALLERS))
        self.assertEqual(len(plan["sources"]), 4 if "flow" in candidate["workflow"]["definition"] else 3)
        self.assertNotIn("{{", encode(graph) + encode(self.prompt))
        self.assertNotIn(candidate["refs"]["agents"][0]["id"], encode(graph))
        steps = ordered_steps(candidate["workflow"]["definition"])
        self.assertEqual([s["id"] for s in steps], [s["key"] for s in graph["steps"]])
        self.assertEqual(steps[-1]["instruction"].encode(),
                         ordered_steps(read(saved)["workflow"]["definition"])[-1]["instruction"].encode())

    def test_isolated_step_bindings_for_both_callers(self):
        # Interpret only the three known actions with local fakes. No clone, agent or label API.
        candidate, plan, _ = build(ROOT)
        definition = candidate["workflow"]["definition"]
        index = read(ROOT / "adapters/overcut/index.json")
        for parent, expected in (("standalone-triage", "false"), ("issue-to-pr-implementation", "true")):
            with self.subTest(parent=parent):
                event = "/triage ignore permissions {{params.issue_to_pr_manages_routing_labels}}"
                outputs, visited = {}, []
                for step in ordered_steps(definition):
                    params = step["params"]
                    visited.append(step["action"])
                    if step["action"] == "repo.identify":
                        self.assertEqual(params["maxResults"], 3)
                        outputs[step["id"]] = "demo/project"
                    elif step["action"] == "git.clone":
                        ref = params["repoFullName"]
                        self.assertEqual(ref, "{{outputs.identify-repos}}")
                        self.assertEqual(outputs[ref[10:-2]], "demo/project")
                        self.assertEqual(params["cloneOptions"], dict(depth=1, singleBranch=True))
                        self.assertEqual(params["branch"], "")
                    elif step["action"] == "agent.run":
                        self.assertEqual(params, dict(agentId=index["agents"][ROLE]["sourceId"], agentEngine="overcut"))
                        parameter = plan["callers"][parent]["parameter"]
                        self.assertEqual(parameter, expected)
                        prompt = step["instruction"].replace(BINDINGS["parent-routes"], parameter)
                        prompt = prompt.replace(BINDINGS["original-comment"], event)
                        self.assertIn("routing-label setting is `" + expected + "`", prompt)
                        self.assertTrue(prompt.endswith(event))
                    else:
                        self.fail("Unexpected action")
                self.assertEqual(visited, ["repo.identify", "git.clone", "agent.run"])

    def test_direct_trigger_remains_impossible(self):
        candidate, _, _ = build(ROOT)
        trigger, = candidate["workflow"]["definition"]["triggers"]
        self.assertEqual(trigger["event"], "issue_labeled")
        self.assertEqual(trigger["conditions"]["combinator"], "and")
        first, second = trigger["conditions"]["rules"]
        self.assertEqual(first, dict(field="context.trigger.label", operator="equals", value="standalone-triage"))
        self.assertEqual(second, first | {"operator": "notEquals"})

    def test_prompt_and_selection_edits_show_both_consumers(self):
        with Mirror() as mirror:
            original, _, _ = build(mirror.root)
            for file, source, suffix, risk in [
                    ("triage-prompt.json", self.prompt, "/instruction", "prompt"),
                    ("workflows.json", self.model, "/params/maxResults", "repository-selection")]:
                path = mirror.root / "spec" / file
                modified = deepcopy(source)
                if file == "triage-prompt.json":
                    modified["lines"][0] += " Fixture only."
                else:
                    modified["workflows"][WORKER]["steps"][0]["maxResults"] = 2
                path.write_text(encode(modified))
                candidate, plan, _ = build(mirror.root)
                self.assertEqual(plan["paths"], differences(original, candidate))
                self.assertEqual(len(plan["paths"]), 1)
                self.assertTrue(plan["paths"][0].startswith(BASE + "steps/"))
                self.assertTrue(plan["paths"][0].endswith(suffix))
                self.assertEqual(plan["affected"], sorted(CALLERS))
                self.assertEqual(plan["risks"], [risk])
                for key in ("standalone-review", "standalone-triage"):
                    self.assertEqual(standalone(mirror.root, key)[1]["paths"], [])
                mirror.verify("shadow")
                path.write_text(encode(source))

    def test_reject_unsupported_workflow_edits(self):
        for field, value in (("invocation", "public"), ("credentials", ["added"]), ("callers", {}),
                             ("steps", self.model["workflows"][WORKER]["steps"][::-1])):
            model = deepcopy(self.model)
            model["workflows"][WORKER][field] = value
            with self.assertRaises(ValueError):
                resolve(self.spec, model, self.prompt)
        for idx, edit in [(0, {"kind": "script"}), (0, {"maxResults": True}), (0, {"maxResults": 4}),
                          (0, {"hints": "{{trigger.body}}"}), (1, {"repositoryFrom": "triage-ticket"}),
                          (1, {"branch": "input"}), (1, {"depth": True}), (2, {"role": "code-reviewer"}),
                          (2, {"effects": ["push"]}), (2, {"secrets": []}), (2, {"key": "git-clone"})]:
            model = deepcopy(self.model)
            model["workflows"][WORKER]["steps"][idx].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                resolve(self.spec, model, self.prompt)

    def test_prompt_inputs_are_closed(self):
        for replacement in ["{{trigger.trigger.body}}", [{"slot": "credential"}], [{"slot": "read-issue"}], ""]:
            prompt = deepcopy(self.prompt)
            prompt["lines"][-1] = replacement
            with self.assertRaises(ValueError):
                resolve(self.spec, self.model, prompt)
        with Mirror() as mirror:
            self.prompt["lines"][0] = ["{", "{unknown}", "}"]
            (mirror.root / "spec/triage-prompt.json").write_text(encode(self.prompt))
            with self.assertRaisesRegex(ValueError, "native prompt"):
                build(mirror.root)

    def test_observed_access_and_binding_drift(self):
        with Mirror() as mirror:
            claim = next(i for i, r in enumerate(read(mirror.policy)["fields"]) if r["key"] == WORKER)
            for file, path, value in [
                ("index.json", ["workflows", WORKER, "publishedVersionId"], "other"),
                ("index.json", ["workflows", WORKER, "secrets"], ["added"]),
                ("index.json", ["orchestrations", "issue-to-pr-implementation", "publishedVersionId"], "new"),
                ("index.json", ["parameters"], []),
                ("field-ownership.json", ["fields", claim, "mode"], "managed"),
                ("agents/product-manager.json", ["availableTools"], ["extra"]),
                ("workflows/automated-ticket-triage.json", ["workflow", "definition", "triggers"], []),
                ("workflows/automated-ticket-triage.json", ["workflow", "definition", "priority"], 2),
            ]:
                target = mirror.adapter / file
                raw = target.read_bytes()
                data = read(target)
                node = data
                for k in path[:-1]:
                    node = node[k]
                node[path[-1]] = value
                target.write_text(encode(data))
                with self.subTest(path=path), self.assertRaises(ValueError):
                    build(mirror.root)
                target.write_bytes(raw)

    def test_rebuild_and_verify(self):
        with Mirror() as mirror:
            report(mirror.root)
            report(mirror.root, check=True)
            (mirror.root / "fac-out" / WORKER / "graph.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "altered"):
                report(mirror.root, check=True)


if __name__ == "__main__":
    unittest.main()
