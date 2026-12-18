# What should survive a refactor? Application goals and evidence in an agent-assisted project

**A design paper · Requirements engineering, acceptance testing and agent responsibilities**

## Abstract

An agent can make a failing test pass by fixing the application, by weakening the test, or by redefining success. Only the first action necessarily addresses the original defect. This paper asks how to preserve the distinction without requiring a second documentation change for every code change. We compare ways of representing product intent, tracing it to executable checks and dividing responsibility for acceptance. The project owner decides desired behavior. Orchestrator alone identifies goal contradictions and uses an optional skill to prepare tailored Claim Briefs. Verifier challenges the implementation. A separate command discovers coverage and prepares new records. Neither mechanism stores the product contract or enforces acceptance. We derive the conditions under which this division reduces maintenance and coordination costs. No performance measurements or claims of superior agent behavior are made.

## 1. Problem and method

Consider a promise: *after a rejected save, the author can still open the last accepted draft*. The interface, test runner and storage engine might all change without changing that promise. Conversely, a product decision to keep a recoverable copy of the rejected edit could change the promise without moving a single file. **The test for a good representation is whether its reasons to change match the product's reasons to change.**

Three questions follow:

1. What must be recorded to distinguish a deliberate change in behavior from a regression?
2. What evidence allows a reviewer to conclude that the application, rather than a substitute, exhibits the behavior?
3. Which decisions need product authority, which need knowledge of the current task, and which benefit from independent observation?

This is a design analysis, not a systematic literature review. We selected sources for distinct problems: goal refinement, change isolation, acceptance criteria, traceability, test oracles and runtime behavior. We compare alternatives against the same counterexamples: a test relocation, a plausible but wrong implementation, a change of intent, a missing dependency and a verifier who becomes an author. A design that loses the approved meaning or reports success without the necessary observations is rejected regardless of cost. Among remaining designs we prefer less duplicated information and fewer mandatory handoffs. These priorities reflect this project's low-churn requirement; a statutory record-retention obligation would take precedence.

### Starting point

The earlier alignment skill offered a useful read-only check. The design skill also maintained a hierarchy with summary status and a separate proof inventory with commands, selectors and gaps. Even a perfectly accurate inventory needs edits when a test moves or the runner changes. Retain the alignment check and the distinction between intention and proof, but derive coverage when needed. Do not migrate old status summaries into product requirements.

The [harness's own goals](../.opencode/docs/goals.md) belong to this project, not to the portable skill. Their original IDs and acceptance obligations carry forward. The archived comparison still requires its original Design instructions; those are historical inputs, not installation candidates. Neither the old comparison nor the presence of a record establishes that a goal has been met.

## 2. Sources and design inferences

Three software engineering results frame the argument. [Van Lamsweerde's account of goal-oriented requirements engineering](https://doi.org/10.1109/ISRE.2001.948567) distinguishes high-level objectives from their refinement into more operational requirements. We retain that distinction without requiring a hierarchy for every application. [Parnas's work on modular decomposition](https://doi.org/10.1145/361598.361623) suggests separating decisions likely to change independently. We apply that idea to records, test implementations and run evidence rather than organizing them all by subsystem. [Barr et al.'s survey of the test oracle problem](https://doi.org/10.1109/TSE.2014.2372785) explains why generating inputs and executing software do not by themselves tell us whether the result is correct. Here the *oracle* is the rule used to judge the observed result. Copying the application's calculation into the test can reproduce the same error twice.

The following sources inform narrower choices. The right-hand column is our interpretation, not a requirement imposed by the source.

| Source | What it contributes | Adaptation for an application |
| --- | --- | --- |
| European Commission, [EU GMP Annex 15](https://health.ec.europa.eu/system/files/2016-11/2015-10_annex15_0.pdf), §§2.4, 2.7–2.9, 3.2–3.7, 3.11 | Set acceptance criteria before execution, investigate deviations and use the user requirements throughout qualification. Factory Acceptance Testing (FAT) at the vendor can be supplemented by Site Acceptance Testing (SAT); reuse depends on whether installation affects the function. | Test the built application against explicit outcomes. If packaging, configuration or deployment could change the result, test that boundary too. A local pass does not establish a deployed claim. Never weaken a criterion just because the run failed. |
| FDA, [Computer Software Assurance for Production and Quality Management System Software](https://www.fda.gov/media/188844/download) | Match assurance effort to intended use and the consequences of failure in medical device production and quality management. | Spend the first integration tests on consequential failures such as lost work or duplicated transactions. Test the relevant limits, not every UI permutation. |
| Cucumber, [Gherkin reference](https://cucumber.io/docs/gherkin/reference/) and [Writing better Gherkin](https://cucumber.io/docs/bdd/better-gherkin/) | Examples describe initial context, event and observable result. Implementation details belong in step definitions. | Use Given/When/Then as a writing aid. Plain Markdown is not an executable test. Reuse native scenarios where they already express the contract; no second specification or new framework required. |
| NASA, [SWE-052](https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695427/SWE-052+-+Bidirectional+Traceability), §§3.3, 3.5 | Identify requirements uniquely and follow many-to-many links between requirements and verification in either direction. | Write each ID once in the canonical records and refer to it from the cases that assert it. Generate the relevant slice of the traceability matrix from test discovery and results rather than committing a second list. |

These are analogies, not a claim of regulatory compliance or a substitute for a project's required change control, validation records or sign-off.

## 3. What belongs in the record?

### 3.1 Facts are not obligations

A **fact** is a stable, falsifiable description of observed behavior in a stated context. An **outcome** is a decision about behavior that ought to hold. Both can be expressed as a condition, an event and an observable result. The difference is who can settle a disagreement.

| Disagreement | Next decision | Invalid shortcut |
| --- | --- | --- |
| The application contradicts a fact | Reproduce under the stated conditions. Determine whether the fact is stale, the observation is unreliable or a regression occurred. | Automatically make today's behavior the new baseline. |
| The application contradicts an approved outcome | Report nonconformance if the observation is valid. Repair only within scope or seek a product decision. | Downgrade the outcome to match the implementation. |
| Two approved outcomes conflict in the same context | Show the owner a concrete case with incompatible expected results. | Let the newest test or the most confident agent choose. |
| There is no applicable evidence | Identify the missing observation. | Treat a lack of failures as confirmation. |

Record a fact only if it materially constrains a decision, has a stable domain meaning and can be checked at a real application boundary. Exclude transient defaults, incidental bugs, ordinary code structure and facts already expressed by an authoritative contract. If present behavior and intended behavior coincide, one approved outcome plus evidence is usually sufficient. A permanent duplicate fact would become a second assertion to maintain. A newly approved outcome does not become a fact just because implementation work starts.

### 3.2 The smallest useful unit

Write a stable ID, a kind (fact or approved outcome) and enough domain language to tell success from failure. Make a condition explicit when changing it changes the answer. For example, “the owner can reopen the draft” and “a different account cannot read it” are separate claims: either can fail alone. A parent goal such as “protect authors' work” explains why both matter but cannot be established by counting its passing children unless the refinement is known to be sufficient. Where two different behaviors are acceptable, specify the allowed alternatives rather than silently requiring both.

Use a simple record until scale requires more. Keep an existing product specification or executable feature file canonical if it already serves that purpose. A small Markdown document is a fallback, not a compulsory parallel standard. Split by independent product decisions, not by package layout. Preserve identifiers when wording changes but the accepted cases do not. Do not recycle an ID for an incompatible promise. If a claim splits, review its old test links explicitly; automatic inheritance would give each successor credit for checks it might not have.

**Low churn is not immutability.** An agreed response limit is part of the contract if exceeding it constitutes failure; yesterday's latency is a measurement. An applicable business date can be input to a rule; the date someone last reviewed the rule is not the rule. Keep history in version control and evidence in the normal reporting system. Neither a timestamp nor an arbitrary expiry period establishes that old evidence is still applicable.

## 4. Traceability without a second inventory

Let `C` be the set of independently checkable criteria, `T` the discovered automated cases, and `L` the relation “case t claims to check criterion c.” `L` is many-to-many. Store the reference alongside the executable case, using a native tag or searchable ID. A record with several criteria may share an ID; if reviewers cannot distinguish partial coverage, give the independently changing criteria stable names. Do not use their ordinal position as identity.

The forward question is “which cases check this claim?” The reverse question is “which approved claim would be affected if this case changed?” Both are queries over the same relation. In particular, a list of record IDs minus linked IDs reveals **unlinked** claims, not necessarily untested ones. A reverse lookup also finds references to nonexistent IDs. Untagged unit tests need not refer to product goals. Failed or filtered discovery cannot establish that a link is missing.

| Representation | Advantage | Failure under change | Decision |
| --- | --- | --- | --- |
| Test paths in each goal plus a maintained matrix | Easy to browse without tooling | A rename changes multiple representations of one relationship | Prefer a generated view; retain mandatory external matrices where required. |
| Tests alone | No separate prose to synchronize | A changed assertion can silently redefine the promise; unmet future outcomes are hard to express | Suitable when reviewed executable specifications already carry independent product authority. |
| Project claims and test-side IDs | A test can move without changing a claim | Tags can be wrong, incomplete or stale | Prefer for mixed stacks; inspect assertions and derive links on demand. |
| A database or requirements platform | Structured approval, baselines and audit workflows | A parallel Markdown copy can diverge | Use as the authority where already required; do not mirror it by default. |

### 4.1 A link is weaker than evidence

For a claim on a particular candidate, ask four questions in order:

1. **Meaning:** Would the assertion fail for a plausible violation? Identify the violating observation before accepting the test.
2. **Boundary:** Did the case exercise the real application and the specific dependencies needed by the claim? A real API can prove an API promise. It cannot establish that a browser submission invokes that API correctly.
3. **Applicability:** Does the run cover this candidate and relevant configuration? A changed storage adapter can invalidate persistence evidence even if the text of the goal and test are unchanged.
4. **Result:** Did all required observations succeed, including negative cases, or is there a failure, skip, conflicting result or missing prerequisite?

An applicable counterexample refutes a universal claim for that context. A finite set of passing examples normally establishes only the exercised cases. Report the tested scope, unresolved gaps and any stronger acceptance rule separately. A blocked run cannot erase a prior failure; a retry that alternates between success and failure calls for investigation. Attach revision, environment, outputs and any exception to the evidence, not the enduring claim.

### 4.2 Worked counterexample: saving a draft

Suppose the application demonstrably lets an author reopen a saved draft. That is a **fact**. The product owner also requires that a rejected edit leave the previous draft intact. That is a **desired state** even before the recovery path works. Neither statement implies the other.

For the latter, start with a saved draft containing A. Submit B through the real application under a documented rejection condition. Assert the rejection, reopen the same draft in a fresh session and compare its content with A. In a control case submit a valid B and require B after reopening. This catches an implementation that discards *all* edits, which would pass the preservation assertion alone. A mocked save response or a success banner cannot demonstrate either stored result.

| Candidate behavior | Rejected B leaves A intact | Accepted B replaces A |
| --- | --- | --- |
| Implements both rules | Pass | Pass |
| Acknowledges saves but discards all edits | Pass | Fail |
| Persists even rejected edits | Fail | Pass |

This is a truth table for three hypothetical implementations, not run data. It shows why “two tests” is not the guiding principle: two variants of the rejection case would still miss the second implementation. The useful pair rules out different mistakes. A fresh session excludes a client-only echo, but does not establish survival across a server restart. If restart durability is required, it needs its own observation.

| Change | What should change in the records? |
| --- | --- |
| Rename a test, replace a page object, switch runners or rerun CI | Nothing. Preserve the test-side link. |
| A regression makes the application lose a draft | Nothing automatically. Report the discrepancy and investigate; don't turn the failure into policy. |
| The owner approves preserving a rejected edit as a separate recoverable copy | Review the affected claim and examples, then update the tests. Keep the old identity only if it still means the same thing. |

## 5. Is a skill the right mechanism?

For the project contract, **no**. For the lead's occasional work of reconciling intent and preparing a brief, **yes**. A useful portability test is to remove OpenCode from a project. A developer should still be able to find the promises, run the application's checks and understand a failed result. Replacing the agent runtime should cost at most the convenience of its workflow.

The distinction follows from [OpenCode's skill loading and permission model](https://opencode.ai/docs/skills/). An eligible agent normally sees a description, not the full skill. Loading requires a separate tool call, and referenced files are not automatically read. A skill permission controls that loading operation. It neither grants nor revokes ordinary project file access, and it does not establish product approval. Thus an advertised skill can be ignored, and a denied skill does not imply that an agent cannot consult a project specification.

| Mechanism | Best use | Why it cannot carry the entire system |
| --- | --- | --- |
| Project specification or native executable examples | Canonical meaning and stable IDs, usable by humans and different tools | A passive document does not ensure anyone consults it. |
| Small standing project or role instruction | Where to find the authority, when to consult it, and how to handle a conflict | Embedding every scenario increases every task's context and creates stale copies. |
| On-demand skill | Orchestrator's method for resolving material goal questions and preparing a Claim Brief | Optional loading cannot enforce a mandatory gate. |
| Explicit command | A bounded operation to discover coverage, normalize existing claims or introduce a new set | A command-only workflow misses ordinary changes that affect an existing promise. |
| Tests and CI | Run the product, check declared ID integrity and publish evidence | A green build cannot decide whether a requirement is legitimate or a given assertion is adequate. |

The minimal architecture is a project-owned contract and the existing test system. Add a short discovery rule where agents would otherwise miss the contract. Add a skill if the procedure is complicated or reused across projects. Add deterministic validation when the record format and test discovery are reliable enough to distinguish an unknown ID from an incomplete scan. A project with mature executable specifications and review controls may need no new skill, schema, command or CI job.

## 6. Who should have access, and who should decide?

There are four separate capabilities: **read a claim**, **load a procedure**, **change a record**, and **attest to an observation**. Treating them as a single permission produces a false choice between sharing everything and trusting a single agent.

### 6.1 Competing arrangements

| Arrangement | Strongest argument for it | Counterexample or limit |
| --- | --- | --- |
| Orchestrator alone sees the goals | One interpretation, little repeated reading | The lead omits “no draft text is returned” from the handoff. A correct denial message hides a disclosure in the response. Neither implementer nor reviewer sees the missing obligation. |
| Verifier owns the goals | The agent closest to execution can insist on testability | An unimplemented promise looks indistinguishable from a bad expectation when only today's application is consulted. The judge could narrow the rule to what it can test. Work without a Verifier would also lack alignment. |
| Every agent loads the entire workflow for every task | Consistent exposure and fewer omissions caused by failure to load | A read-only lookup pays for a workflow it cannot perform. All agents may inherit the same mistaken interpretation. Exposure does not guarantee comprehension. |
| Every task agent **may** load one skill on demand | A common vocabulary, less reliance on the lead and little extra body text when unused | If the skill mixes observation with record maintenance, some roles receive irrelevant procedures. Sharing it still does not guarantee that a mandatory check runs. |
| Every authorized task agent can consult the project contract; procedures follow the task | Direct access to the original meaning, without distributing decision authority | Requires a discoverable source and clear role boundaries. A badly scoped handoff can still direct attention to the wrong claim. |

The last two options are compatible. **Broad access to meaning is the default; broad access to a skill depends on its contents.** If a short, read-only method for interpreting a specialized goal format is genuinely needed by everyone, advertise it to all task agents. If each claim is intelligible on its own, the extra procedure buys little. Do not create two competing definitions of goals merely to customize permissions. A project using ordinary language can share one document and keep the procedure narrow.

### 6.2 Recommended allocation for this harness

Only Orchestrator can load the [goals skill](../.opencode/skills/goals/SKILL.md). Subagents can still consult an authorized original record directly if the assignment lacks a needed detail. Reading an acceptance criterion does not require learning how to reconcile conflicting product decisions or prepare assignments for other agents. Coverage discovery and record preparation remain in [a separate command](../.opencode/commands/discover-goals.md) reused by [installation](../install.md).

**The trigger is a decision, not the size of the diff.** An explicit request for goal alignment or a Claim Brief warrants the procedure. Otherwise, ask whether consulting project goals could resolve a material question about intent, preserved behavior or acceptance. A clear typo fix, a well-specified repair or a handoff alone does not warrant loading it. A one-line change to what counts as a rejected save might, if it is unclear whether the previous draft must survive. A question that emerges during implementation can trigger the procedure then, rather than at task intake.

| Participant | Access and responsibility | Limit |
| --- | --- | --- |
| Product owner or designated authority | Decide intended behavior, settle conflicting outcomes and approve changes to the canonical record | A passing test does not substitute for this decision. |
| [Orchestrator](../.opencode/agents/orchestrator.md) | Manage goal interactions, identify contradictions across records, requests and evidence, reconcile intent with the owner, and select each assignee's portion of the Claim Brief | Cannot invent approval, waive required acceptance or treat its own summary as the only source. |
| [Worker](../.opencode/agents/worker.md) | Implement the assigned behavior and assertions, run focused checks and return results or missing decisions | Author checks remain author evidence. An implementation assignment alone does not authorize changing the promise. |
| [Verifier](../.opencode/agents/verifier.md) | Check the brief's criteria and challenge the integrated candidate with a distinct observation; handle interactive UI evidence | Report observed failures and unclear expectations. A permitted repair makes the affected rerun author evidence. |
| [Scout](../.opencode/agents/scout.md) | Answer the specific lookup question with source evidence and uncertainties | Discovery is not execution, goal reconciliation, approval or editing. |

This favors **Orchestrator as steward, not sole reader; Verifier as a challenger, not a requirements owner**. There is no analogous need for title generation, summarization or other unrelated roles. Product access restrictions still apply, and private evaluation material must never be repackaged as product goals for trial agents.

**Why centralize contradiction detection?** Orchestrator sees the user's corrections, the relevant product decisions and evidence from several assignments. An assignee may see only one side of an apparent conflict. Asking every agent to reconcile its own subset risks different interpretations and repeated discovery. The trade-off is that a plausible but incomplete brief may never trigger a lookup. Orchestrator therefore has to compare the evidence returned with the original criteria, not just with the shorter brief it sent.

For example, a brief says “deny access.” Verifier can report “the response denies access but contains draft text” without deciding what the product contract requires. If the expected response contents matter and are unclear, Verifier can look up that criterion. Orchestrator identifies the contradiction with the no-disclosure requirement. If Verifier reported only the denial status, disclosure remains unverified; the lead requests the missing observation rather than assuming success. Independent choice of counterexamples does not require independent authority over product intent.

**When would we change the recommendation?** If a role cannot distinguish a conditional promise from an unconditional one because the domain semantics exist only in the skill, move those semantics next to the contract. If the remaining reading method is trivial, a short project convention could replace the skill. A missing required observation calls for an executable gate or explicit assignment, not a broader skill grant.

### 6.3 Operating sequence

1. **Discover before adding.** At adoption, look for existing sources of product intent and tests in the application. Normalize their meaning without making observed behavior into policy. Respect ownership and resolve ambiguous conversions with the owner. With no supported claims, create nothing. A repeat with unchanged meaning should produce no diff.
2. **Scope ordinary work.** Consult the affected claims when the requested behavior, preserved invariant or acceptance boundary is uncertain. A diagnosis remains read-only. An unrelated cleanup does not trigger a project-wide goal review.
3. **Resolve drift explicitly.** If a new request conflicts with an existing outcome, identify the incompatible example. A correction can supersede the current task without authorizing a permanent record edit. Surface any remaining discrepancy rather than silently synchronizing the two.
4. **Verify proportionately.** Use existing automated checks and distinct failure cases. Bring in Verifier for interactive evidence, required independent execution or a consequential unresolved risk. Freeze the candidate for the observation; if it changes, reassess affected evidence.
5. **Report, do not rebaseline.** State what passed, failed, was blocked or was not checked against the relevant claims. Record misses and execution details outside the goals. An approved change of meaning, not the report itself, starts a record revision.

### 6.4 Claim Brief: one claim, different assignments

When the procedure is needed, Orchestrator builds a **Claim Brief** in the conversation, not another managed file. It selects the relevant parts for each recipient: **claim and original source; requested change or unresolved decision; behavior to preserve; assignment and limits; evidence needed**. An execution assignment also needs the candidate to examine. These details can fit in a few sentences; an ID alone cannot replace them. Scout may need only a lookup question and a boundary. Worker needs the intended change and preserved behavior. Verifier needs the expected observations and candidate, not a script that simply repeats the author's approach.

Subagents use their portion first. If it is sufficient, they do not reread goals. Otherwise they consult only the missing criterion and send remaining uncertainty or unexpected evidence back to the lead. A material correction changes the affected assignments, not necessarily the project record. Orchestrator updates those recipients and reassesses which observations remain applicable.

Consider an author who wants to recover text rejected by the server. The same promise, “rejected edits must not replace the last accepted draft,” supports five different operations:

| Operation | Recipient and useful input | Expected output |
| --- | --- | --- |
| Reconcile with the user | Orchestrator: does recovery mean a separate copy or replacement of the accepted draft? | A decision on the concrete incompatible case, not a general request to reconfirm everything. |
| Propose a change | Orchestrator, with Worker input if needed: the owner chose a separate copy | A minimal before/after example showing what changes and what remains true. A proposal alone is not approval to edit records. |
| Implement | Worker: preserve accepted A and make rejected B recoverable separately | The change, meaningful automated cases and focused author results. |
| Perform integrated checks | Verifier: exercise the resulting candidate through the real application and compare both observable values | Per-claim observations, including failures or unavailable boundaries. |
| Challenge the implementation | Verifier: what plausible mistake would pass the supplied cases? | A distinct counterexample, for example checking that a later valid save still replaces A, or a reason no extra check adds evidence. |

**Checking and challenging answer different questions.** Checking asks whether the specified examples pass. Challenging asks whether a wrong implementation could pass those examples. One Verifier assignment can do both. Worker still needs fast feedback while editing: routing every compile or focused test through Verifier would add a handoff before the author knows the change is ready. Conversely, a Worker's green result cannot substitute for required independent evidence. If Verifier repairs the candidate, its affected rerun is author evidence too.

This is a handoff pattern, not a five-stage pipeline. An unambiguous repair may need no reconciliation, no record change and no separate reviewer. Orchestrator can surface a contradiction without initiating a repair. Keeping the brief transient prevents test locations, revisions, run status and coordination history from creeping back into the goal system.

## 7. Theoretical performance and maintenance costs

These models describe conditions, not forecasts. They do not assign measured token costs, defect rates or probabilities to any agent.

### 7.1 Write amplification

Count editorial updates over a fixed period. Let `S` be semantic claim revisions, `M` test relocations that invalidate a stored locator but preserve the claim and tag, and `R` result refreshes that would alter a stored status. For a design that actually stores each of these in the goal file, with one edit per event and no batching, the burden is `S + M + R`. With stable claims and test-side references it is `S`. The difference is not free: creating or changing real relationships still requires test-side edits, and generating reports costs work. The gain is that moving a test or rerunning a suite alone requires **zero goal edits**. A matrix already generated from stable keys can achieve the same property.

For `C` criteria, `T` cases and `L` explicit links, building both directions of a relation with hash indexes takes expected `O(C + T + L)` operations after discovery, using these symbols for counts. This excludes parsing the source tree, interpreting assertions and executing the application. It does not establish that a generated view is faster for a small team reviewing a handful of cases. A hand-maintained view can be reasonable when relationships rarely change and a formal process requires it.

### 7.2 Optional context versus mandatory context

Suppose `N` independent agent contexts would each receive `B` tokens of procedure if it were always included. With on-demand loading, let `D` be the effective description overhead per context, `p` the fraction loading it once and `H` the additional interaction overhead in token equivalents. The simplified totals are `N·B` and `N·[D + p·(B + H)]`. Optional loading saves input under these assumptions only if `D + p·(B + H) < B`. Granting access is not equivalent to paying for the body in every context. Repeated advertisements, caching, multiple model steps, context reuse and latency can change the comparison.

This model also shows a limit: if nearly everyone needs a short rule, placing it in standing guidance may be cheaper and more reliable than rediscovering it. If almost nobody needs the full initialization procedure, loading it universally is hard to justify. Neither calculation captures the cost of missing a requirement. A mandatory safety or acceptance condition must not depend solely on optional retrieval even when retrieval is cheap.

### 7.3 When is a second agent worth the cost?

For discretionary checking, let `q` be the probability of a material defect remaining after author checks, `d` the conditional probability that the proposed review detects it **given that it escaped those checks**, `V` the avoidable loss if caught and `K` the added review, delay and follow-up cost in the same units. With a single defect class and effective remediation, the expected net gain is `q·d·V − K`. In practice these inputs are uncertain; the useful question is what distinct mistake the reviewer could catch. Repeating the same oracle may make `d` small even for a highly capable reviewer. Independent observation of a different boundary can make the review valuable. Required independence and exclusive UI ownership are constraints, not economic options.

## 8. Limits and conclusion

The analysis cannot establish that agents will discover the right claims, that a particular model follows instructions reliably, or that sharing a skill lowers real latency or cost. It assumes meaningful identifiers, accessible product authority and a way to exercise relevant behavior. Some outcomes, such as long-term usability or time through independent acceptance, need evidence beyond a deterministic integration test. Test the observable parts, identify what remains unresolved and avoid relabeling a convenient proxy as the full outcome.

The design succeeds on its own terms if a test can move without editing a goal, a failed run cannot silently redefine success, and a reviewer can recover an omitted obligation from the original project source. **Share the contract, assign decisions explicitly, and keep the evidence independent of the text it evaluates.** The useful part of a skill is the method it teaches. The goal system should continue to work without it.
