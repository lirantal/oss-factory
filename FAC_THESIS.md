# FaC — Factory as Code

*Founding conversation · OSS Factory · 21 December 2026*

## How we got here

We started by asking why the Explorer showed three orchestrations when the factory had fourteen. The published inventory was already in the repository. The Explorer was showing only the three delivery paths. Making the eleven standalone paths visible raised a harder question. How could a maintainer see the shape of the factory without reading every workflow?

The nested canvas gave us a useful way to read Issue to PR. Open Plan to see the alternatives. Open Implement to see the steps. Open Review to see where a fix sends the work next. The route map showed how those paths connect. Then we asked where the phases themselves came from. We had drawn relationships that a maintainer understood, but the runner had no corresponding reusable Review definition.

Review made the cost of that gap concrete. All three delivery paths use Code Review and Fix Review Comments. A push in PR to Ready has to return to CI before another review. PR to Merge has a separate merge verifier. Issue to PR can require security evidence. A good abstraction has to preserve those differences, including who can act, on which revision, and with what evidence.

We [modeled the shared pass](docs/REVIEW.md), shipped [phase metadata](spec/phases.json), and tried composition in unpublished drafts. The three parent editors could select the same two workflows. We found no way to select the Review orchestration as a child. The existing CI and fork delivery checks also depend on the sequence of steps in one instance. An extra event or a second supervisor could break that chain.

That led to a different question. Could we define Review once in Git and generate the configuration each parent already understands? We realized that doing so would change who owns the factory. Once the repository describes what *should* be running, we also owe maintainers a way to see what *is* running, understand the difference and recover if an update stops halfway.

Liran proposed the name **FaC, Factory as Code**, after the exchange below. This document preserves the argument at the point we decided to pursue it. The proposed ownership change is gradual. At this writing, the live published configuration still governs execution.

## The conversation, verbatim

The speaker headings below are editorial. The two exchanges retain the original wording, including the tables, diagrams and provisional recommendations.

### Liran — What does this mean in practice?

Before we go down the compiler route, can you explain to me what it means in practice and simple terms for us? how is it changing the way we're managing workflows/orchestrations? how is it deviating from our current model and approach? how is it relating to the work in oss-factory and is it something specific to overcut or a general abstraction? Don't complicate or confuse me with a lot of information

Then for later based on my decision I may ask you to continue and use Review as our first example, define it once in oss-factory and generate the 3 parent orchestration configs. I want to see the diff against what's live in Overcut before we publish anything.

### Codex — The configuration generator

Think of the compiler as a **configuration generator**. It takes the factory definitions we maintain in `oss-factory` and translates them into configurations that Overcut understands.

## Today vs. proposed

| | Today | With a compiler |
|---|---|---|
| Where we author automation | Overcut | `oss-factory` |
| Source of truth for execution | Overcut | `oss-factory` |
| Repository's role | Design, snapshot, testing and rebuild | Design, generation, testing and deployment |
| Shared orchestration logic | Maintained separately in each parent | Defined once and reused |
| Overcut's role | Authoring and execution | Execution |

## A practical example

Suppose we decide to change how Review handles unresolved findings.

**Today**, we need to update the supervisor instructions in all three orchestrations individually, publish them, then synchronize `oss-factory`.

**With a compiler**, we change the Review definition once in `oss-factory`. The generator produces three updated Overcut configurations, preserving each parent's specific behavior.

```text
oss-factory
  ├── Review (defined once)
  ├── Issue to PR
  ├── PR to Ready
  └── PR to Merge
           │
       Generator
           │
           ▼
  Three Overcut configurations
           │
       Review diff
           │
       Publish
```

Overcut continues running the same workflows and orchestrations it understands today.

## Is this Overcut-specific?

**The abstraction is general. The generator's output is Overcut-specific.**

We'd keep the reusable definitions in `spec/` and the translation logic in `adapters/overcut/`. If we move to another platform someday, we could build another adapter.

This fits the architecture we've already established in `oss-factory`.

## What's the downside?

We'd own a little more tooling. We'd also need discipline around direct edits in Overcut so they don't get overwritten by the generator.

## My recommendation

Start small. Only introduce generation for shared orchestration logic. Leave individual workflow definitions and everything else as they are.

For our first experiment, I'd aim for **zero behavioral changes**:

1. Define Review once in `oss-factory`.
2. Generate the three parent orchestration configurations locally.
3. Compare them against the actual published Overcut configurations.
4. Review every difference together.

**No publishing, no changes to live automation.** We can decide whether the approach earns its keep based on that diff.

### Liran — The ownership question

Ok so you're basically saying we are making a very significant architectural change in how the factory is maintained. The source of truth is no longer Overcut, but rather the oss-factory repo. Yes?

On one hand, that's actually beautiful because then Overcut or any other vendor (say warp.dev, Tessl, Factory AI etc) all become potential targets to deploy the factory design via, assuming we build a respective "adapter" for each of them to translate from our oss-factory to each one. Right now, we're going to build one for Overcut.

On the other hand, it completely turns everything around, per your Today vs Proposed table above where we just used oss-factory as a sort of documentation and accompanying design, but now it becomes the de-facto source of truth and will need to maintain specific "adapters" or sort of deterministic schema that defines how to "roll" or "deploy" the factory, or parts of it, as we build and extend it, which as other technical implications like needing to potentially manage drift, versioning (I guess we get that with git), and idempotent updates.

Did I get it right?
So, my gut is that this is an interesting concept re-design that we've now entered and I'm not particularly against it. In fact, like I said above, there's a beauty to this and I am growing to like it. But I want to ask you to think this through and tell me if you confidently think this is a good avenue for the next evolution of our oss-factory project and if so we'll action it with a proper plan.

### Codex — The architectural recommendation

Yes, you've understood it exactly. And I think we're at a genuinely important architectural decision for OSS Factory.

We've gone from building a collection of reusable maintenance automations to considering **a declarative, vendor-independent software maintenance factory.**

## What we're really proposing

The closest analogy is Infrastructure as Code, like Terraform.

You describe the desired state of your factory in Git. An adapter translates that desired state into the configuration a particular execution platform understands.

```text
                    oss-factory
                  Source of truth
                         │
           ┌─────────────┼─────────────┐
           ▼             ▼             ▼
         Spec         Policies       Tests
           │             │             │
           └─────────────┼─────────────┘
                         │
                  Factory tooling
                Validate · Plan · Apply
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
       Overcut         Warp          Factory AI
       adapter        adapter         adapter
```

The additional adapters are hypothetical, of course. Each platform would need a compatibility assessment.

## Why I think this is a good direction for us

There are five reasons I'm particularly convinced.

**1. We're already experiencing the problems it solves.**

Review is our first concrete example. We have shared behavior across three orchestrations, different policies for each caller, and a platform that doesn't currently expose the composition we want.

**2. We're already doing half the work.**

We have a canonical spec, stable identifiers, configuration exports, validation scripts, regression tests, deployment records and a vendor adapter directory. We're already maintaining two representations of the factory.

This evolution would change the direction of synchronization.

**3. GitHub becomes our change-management system.**

Imagine changing the factory through a PR that shows:

- Which orchestrations will change.
- Which workflows are affected.
- Whether permissions or trust boundaries change.
- Whether the regression tests pass.
- What the resulting Explorer will look like.
- The exact proposed changes to Overcut.

That's particularly valuable for automations that can write code, approve CI runs and merge PRs.

**4. Vendor independence becomes a practical capability.**

We could evaluate another execution platform without manually rebuilding the entire factory from memory. Some capabilities will inevitably be vendor-specific, but we'd know precisely which ones.

**5. The Explorer becomes substantially more valuable.**

It would visualize the same desired state that generates the deployed factory. Eventually, it could even distinguish desired state from actual deployed state.

## Where I would exercise caution

There is a real danger of accidentally building our own orchestration platform.

I would deliberately avoid that.

| We should own | The execution platform should own |
|---|---|
| Factory architecture | Runtime execution |
| Reusable phase definitions | Agent scheduling |
| Routing policies | Instance management |
| Permission requirements | Credential storage |
| Configuration generation | Execution infrastructure |
| Validation and regression tests | Runtime logs and monitoring |
| Deployment planning and drift detection | Native execution capabilities |

We should also avoid designing a universal abstraction around the lowest common denominator of every possible vendor. An adapter must be able to declare that a capability is unsupported and refuse an unsafe deployment.

## What technical responsibilities we'd inherit

You've correctly identified most of them.

| Responsibility | Proposed approach |
|---|---|
| Versioning | Git commits plus recorded vendor deployment versions |
| Drift detection | Compare desired configuration against live published configuration |
| Idempotency | Applying unchanged configuration produces no updates |
| Change preview | Generate a deterministic plan before applying |
| Rollback | Reapply a previous known-good definition with compatibility checks |
| Secrets | Reference credential names and requirements only |
| Vendor-specific features | Explicit adapter extensions |
| Manual vendor edits | Detect and reconcile before overwriting |
| Deployment failures | Record partial progress and support safe recovery |

One important distinction is that **Git records what we intended to deploy. We still need a deployment record proving what actually became active.**

## How I'd evolve the project

I'd approach this incrementally.

| Phase | Objective |
|---|---|
| 1. Architecture | Define the desired-state model, ownership boundaries and design decisions |
| 2. Read-only compiler | Generate Review across the three parents and compare against live Overcut |
| 3. Planning | Introduce deterministic configuration diffs and drift detection |
| 4. Deployment | Support explicit, version-aware, idempotent updates |
| 5. Expansion | Gradually bring other phases, workflows and agents under management |
| 6. Portability | Validate the abstraction against a second execution platform |

Overcut would remain the operational source of truth until we prove the new model works. We would transfer ownership incrementally, component by component.

## My verdict

**Yes, I confidently recommend pursuing this direction.**

I'm highly confident in the value of declarative ownership, reusable composition, change planning and drift detection for our factory. I'm less confident about how portable every individual capability will ultimately be, which is something we should validate through experience.

I wouldn't commit us to building a full Terraform-like ecosystem today. I'd commit us to establishing the architecture that allows one to emerge if justified.

And there's a broader opportunity here that I find particularly compelling for an open source project.

Someone could eventually fork `oss-factory`, configure their own repositories, policies and maintainer preferences, select a supported execution platform, and deploy their own software maintenance factory.

That's a considerably more interesting open source project than a public snapshot of your personal Overcut configuration.
