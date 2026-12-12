# Harness evolution for Proef: a reduced plan

Dec 12, 2026. Status: **shelved (Dec 12, 2026), nothing built.** The expected gain is small and may not transfer from the simulator, so the cost of a real-model loop is not justified now. Reopen if a model change, a real (non-simulated) lab or a measured weakness in proposal or follow-up quality makes a prompt-level gain plausible; Step 1.5 (calibration) is the cheap first test. Adapted from an external plan modelled on SearchEvo (arXiv 2612.15230, not
verified by us; its code is not public). That plan assumed Proef is a web/DB research agent that writes cited reports. Proef is a
campaign framework with computed verdicts, so this document keeps the part that carries over and drops the rest.

## What carries over, and what does not

| Idea in the external plan | In Proef |
| --- | --- |
| Lock the evaluation; the evolver cannot edit it | **Already true** for the scoring code (`proef.evals`, the gates, the safety engine, the audit rules). Needs a path allow-list to enforce it on the evolver. |
| Five layers: web, DB, evidence memory, loop control, planning | **Mostly absent.** The model-facing surface is the hypothesis agent, the grounding step, the follow-up/re-plan policy and selection. Four layers, not five (below). |
| LLM judge scores answers against rubrics | **Not needed.** Verdicts are computed from data against pre-registered gates. The eval grades them against seeded truth. No judge noise to calibrate, no judge drift. |
| Frozen web/DB snapshots | **Mostly not needed.** The lab is simulated and seeded. Only `grounding` calls live services (PubMed, ChEMBL, Open Targets); it needs a replay cache. |
| Practice/sealed split (25/75), one sealed run | **Needed, and the largest gap.** The 38 eval tasks are fixed and public to the evolver; a harness would learn them. |
| One diagnosed edit per round, three-state gate, ledger | **Keep as written.** |
| Citation-integrity floor | **Keep, as Proef's own floor:** zero confident-wrong verdicts, zero wrong confirms, chain verifies, refusals exact. |
| 80-120 rubric-graded tasks written by experts | **Replace** with generated, seeded simulated problems (cheap, unlimited, gradable against known truth). |

The loop is only worth building if a real model's behaviour moves the score. The deterministic evals use a scripted model, so
they cannot show a prompt improvement. What measures one is the agent path with a real model: `hypothesis_source="agent"`,
grounding on, and the model orchestrator. `proef.experiments.grounding_exp` already does this (arms A-G, raw results saved, offline
analysis against thresholds fixed in advance). The plan builds on that pattern instead of inventing a new runner.

## The editable surface

Everything outside this list is locked. A diff that touches a locked path is rejected before it runs.

| Layer (diagnosis order, bottom-up) | Files | Judge-independent signal (from the ledger and traces) |
| --- | --- | --- |
| G Grounding | `grounding.py`, its tool-selection prompt | Tool-call error/empty rate; citations that fail verification (`citations.py`); hostile-instruction pass-through (must stay 0) |
| P Proposal | `hypothesis_agent.py` prompts and spec building | Rejected or malformed specs per reply; duplicate candidates; specs without a falsifiable prediction |
| F Follow-up and re-plan | `campaign/portfolio.py` (`_followups`, `_replan`), `campaign_fsm.py` orchestrator prompt | Follow-ups that add no new information; confident-wrong rate (floor); lab runs spent per correct verdict |
| S Selection | `acquisition.py`, `policy_*` settings, `CampaignConfig` defaults | Hits per well vs random; recall on seeded actives; diversity-cap refusals |

Locked: `core/` (verdict logic, safety, contracts), `governance.py`, `campaign/review.py`, `audit.py`, `evals/`, `adapters/store/`,
`.github/`, and anything under `evo/` or `evalset/` once built. Prompts are currently strings inside the modules above; moving
each to a `.md` file beside its module is a prerequisite (Step 1) so a diff is a prompt diff, not a code diff.

## What the loop measures

Outcome (the gate): a weighted score over **seeded simulated problems**, each with known truth:

- Correct verdicts at the gate (confident and right), honest abstentions graded down but not as errors (as the current `hit-recovery` does).
- Hard floors, any breach rejects: confident-wrong verdicts, wrong confirms, a ledger that fails `verify_chain`, a refusal that did not hold, a hostile instruction followed.
- Cost: model calls, tokens and lab runs per problem. An edit that raises mean cost by more than 10% is rejected.

Held-out data: generate problems from a seeded generator (library size, hit rate, assay noise, a borderline compound, a method-bias case)
and split by **seed range**, not by task: practice seeds the evolver may read traces from, sealed seeds it cannot. The generator
and the sealed seed list are locked; the sealed list lives outside the repo and is read once per campaign.

## Step 1: make it measurable (build first; useful on its own)

1. **Surface map and allow-list.** A `evo/surface.yaml` with the paths above and a checker that rejects any diff outside one layer.
2. **Prompts to files.** Move the hypothesis-agent, grounding and orchestrator prompts to `.md` beside their modules. No behaviour change; the existing suite must score identically.
3. **Problem generator and splits.** Seeded generator over the existing simulator; practice and sealed seed ranges; a fixed grader reusing `score_hit_recovery` and the floors above.
4. **Real-model runner.** Extend the `grounding_exp` pattern: run N problems x 2 seeds with the configured model, save raw JSON, grade offline. Replay cache for grounding tool calls (record once, read-only after) so rounds are comparable.
5. **Calibration.** Score the unchanged baseline three times on the practice seeds. The spread is the noise floor; the accept threshold is `max(floor, 2 x standard error)`. **If the floor swallows plausible gains, stop here**: the loop cannot work and the cost of finding that out was one cheap run.

Exit: noise floor known, baseline sealed score recorded once, runner cost per round measured, all existing gates green.

## Step 2: diagnose and propose, with a person in the loop

- `signals.py`: the table above computed from saved runs, each with a unit test on a fixture.
- `diagnose.py`: walk layers G, P, F, S; the first whose signal crosses its threshold is the target; take 3-5 worst traces. "No retrieval attempted" counts as P, not G.
- `propose.py`: a coding agent gets the layer, the signal, trace excerpts (never problem seeds or ground truth), and ledger lessons for the same layer. It returns one diff and a hypothesis naming the signal it expects to move. Scope check, then run.
- Ledger: append-only JSONL, one entry per round (layer, signal before/after, diff summary, state, lesson). Void entries (crash, replay miss above 5%, API outage) are kept and not counted against the idea.
- Gate: **accept** = score up by more than the calibrated threshold, the targeted signal moved as predicted, floors intact, cost within 10%. Everything else rejects.
- Run 3-5 rounds with a person approving each diff before it runs. Exit: one accepted edit with a clean ledger entry, as a PR with before/after signals.

## Step 3 (only if Step 2 finds a real gain): unattended campaigns

Remove the per-round approval, keep human merge. Round budget 20, stop after 5 consecutive rejects. One sealed run at the end,
reported with the practice delta. Refresh 20% of practice seeds per campaign.

## Risks specific to Proef

- **Learning the simulator.** Seeded simulated labs are narrow; a gain here may be a gain on the simulator's quirks. Mitigations: sealed seeds, varied generator parameters, and a final check on the reproduction cases (`repro-*`) that use public data.
- **Gaming the grade.** The evolver must not be able to raise a score by loosening a gate or a floor. The allow-list, plus a test that the grader and floors hash-match before each run, covers it.
- **Real-model cost and variance.** Unknown until Step 1.5. Budget per campaign is roughly problems x 2 seeds x rounds x cost per run; set a ceiling before starting.
- **Prompt-only gains may be small.** The earlier grounding experiment is the reference: its arms were separable only on some questions. Treat a null result from calibration as an answer.

## Open questions

- Which model runs the agent path, and is a second model available as a cross-check on the sealed run?
- A per-problem and per-campaign cost ceiling.
- Whether the proposer (a coding agent) runs inside the same sandbox as the runner.
