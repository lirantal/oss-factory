# Second target selection · Phase 6

The smallest useful test must distinguish an authorized `/review` request from a read-only requester, preserve the same PR head, stop on uncertain scope and terminate after one worker. It must run locally on synthetic evidence without a provider account. The second target should also exercise a different native format and execution model.

| Candidate | Fit for this experiment | Constraint |
|---|---|---|
| GitHub Actions | Our repository already uses Actions. A reusable workflow accepts a typed string input, runs ordered steps with conditions and exposes a result. Its YAML and step programs can be inspected separately. | A local test can exercise the exact programs and a limited set of conditions. Hosted scheduling, identities and event delivery need independent evidence. |
| AWS Step Functions | A state machine could model decisions and terminal states explicitly. | We have no state machine integration in this checkout. AWS describes [Step Functions Local](https://docs.aws.amazon.com/step-functions/latest/dg/sfn-local.html) as unsupported. This would add a service emulator to the first offline proof. |

**Selection** · GitHub Actions, restricted to reusable, synthetic trace workflows. Use [workflow_call and permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) with one JSON string, an empty permissions map and no requested secrets. Run trusted local code with fixture data passed through the environment. Emit only fixed [step outputs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#setting-an-output-parameter). Leave generated workflows outside the dispatch directory.

Start with Review, then exercise the same adapter on standalone Triage to test whether scope, item kind and revision requirements stay distinct. Use the portable case inputs and the independent expected paths. Never call the portable reference evaluator to produce the second adapter's results.

## Compatibility boundaries

- **Entry** · The adapter consumes synthetic normalized events. A future native reader needs to distinguish [issue comments on issues and pull requests](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#issue_comment) and preserve opening, sender and request identity.
- **Authorization and evidence** · Require a matching target, original requester, permitted role and successful final results with matching producers and attempts. A fixture can attest only to the behavior of those comparisons. Live evidence must come from trusted sources outside the caller input.
- **Revision and effects** · Match the requested PR head at checkout and immediately before a simulated post. Preserve issue revision through Triage. No repository checkout, model, labeling, closure or posting takes place.
- **Limits** · One serial path with each permitted worker visited at most once. Project-wide concurrency and idle semantics, native approval gates, delivery loops and active-instance recovery are outside this profile. Report a gap instead of guessing a translation.
- **Isolation** · Start a fork unbound. Require explicit destination settings and an isolated staging target for a synthetic binding check. Keep both targets read-only and every output non-deployable.
