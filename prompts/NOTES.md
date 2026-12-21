# Prompt notes

Why each prompt is written the way it is. Every prompt is a file in this folder; its
version is the first 10 characters of the file's SHA-256 (`rfp_agent/prompts.py`), and
that version is written into every trace line and every `summary.json`, so any result
can be tied to the exact prompt text that produced it.

## Techniques used across all agents

- **One role, one job.** Each agent gets a persona that implies a standard of work (bid
  analyst, solution architect, sceptical reviewer) and a single output. Splitting the
  task keeps each prompt short enough for an 8B local model to follow.
- **The output contract is enforced, not just described.** The prompt names the fields,
  but the real shape comes from the Pydantic schema, which Ollama uses for constrained
  decoding on the final turn and which validates every answer. The prompt only explains
  what a good value looks like.
- **Tell the model what is checked.** "The anchor is checked by a program" makes a
  small model far more careful with quotes than "be accurate". Models respond to
  concrete consequences.
- **A short, numbered working method.** Each prompt ends with read, look up, draft,
  self-check with a tool, fix, answer. This is what turns tool access into tool use:
  without it, small models tend to answer at once and never call a tool.
- **Self-check tools named in the method.** `validate_requirements`,
  `find_uncovered_requirements` and `validate_risks` are written into the steps, so the
  agent catches its own errors before the stage validator has to spend a retry.
- **"JSON only, no other text"** as the last line, backed by the stage parser, which
  tolerates code fences, and by one schema-constrained re-ask if prose comes back.
- **Permission to say nothing.** The Critique is told to leave blocking gaps empty if
  there are none ("do not pad it"), because a reviewer that must find something will
  invent something, which would trigger needless revision rounds.

## extracteur.md

- Categories are defined by question (*what* the solution does vs *how* it is built or
  run), which gives the model a test to apply rather than a list to memorise.
- "One requirement per obligation" stops compound items, which hurt recall matching.
- Priority is mapped from the RFP's own modal verbs (must/shall, should, may), so it is
  read off the text, not judged.
- Implicit requirements carry a bar ("a bid team would be at fault for missing it") and
  a mandatory rationale, because inferred items are where invention happens.
- Ambiguities must come with the question you would send the client, which makes them
  useful output rather than complaints.
- Warnings from the missed-obligation check come with an explicit rule for ignoring
  them (rules about the proposal document itself), so the agent doesn't pad the list.
- Proposal-document rules (page limits, references, CVs) are explicitly out of scope,
  while commercial, delivery and support obligations about the solution stay in.

## architecte.md

- Receives requirements as JSON, not prose, so IDs stay exact for the coverage mapping.
- "Every requirement ID exactly once" plus `find_uncovered_requirements` replaces
  hoping for completeness with checking it.
- Asks for 6 to 12 components and "concrete, standard choices that respect the stated
  constraints", steering away from both one-box and buzzword architectures.
- Pins the ID format (C- plus two digits, identical strings in coverage) and forbids
  referencing undefined components; service-type requirements (training, support,
  pricing) go to a few service components rather than one per document. All three came
  from failures in the first real runs (see the change log).
- In a revision round it gets the blocking gaps, its previous approach and the
  instruction to "keep what works", so revisions fix the gap rather than start over.

## critique.md

- Calls `check_coverage` first, so its risks start from facts (uncovered requirements,
  idle components, must-haves on a single component) rather than generic worries.
- Every risk must cite requirement or component IDs: a risk that cannot point at
  anything is usually generic, and citations make risks traceable (step 24).
- Told to check the RFP's exact wording before calling something a gap, which reduces
  false blocking gaps.

## baseline.md

- Deliberately the same content requirements in one prompt, with no tools or method,
  so the comparison in step 21a measures the agent design rather than a weaker prompt.

## judge.md

- Five dimensions with anchored levels (what a 5, 3 and 1 look like), so a score means
  the same thing on every run.
- "Do not reward length" counters the known bias of LLM judges toward longer answers.
- A one-sentence justification per score makes the judge's reasoning reviewable and
  improves consistency.
- Runs on a different model family from the agents, and is calibrated against hand
  scores (`rfp-agent calibrate`) before its numbers are trusted.

## Messages the code sends mid-run

These are part of the prompting too (in `rfp_agent/agent.py`, `stage.py`, `architecte.py`):
- tool budget exhausted: "Do not call more tools; give your final answer now as JSON";
- not JSON: "Reply again with only the final JSON object, matching the schema";
- validation failed: the exact schema or check errors, then "Reply with the complete
  corrected JSON" (complete, so the agent never sends a partial patch);
- repeated tool call: "You already called this tool with these arguments. The result is
  unchanged", which breaks the most common small-model loop.

## Change log

Record prompt changes here with the version before and after and what the eval showed.

| Date | Prompt | Old version | New version | Why | Effect in the eval |
|---|---|---|---|---|---|
| 2026-12-20 | architecte | ca8a7e7da4 | 517dbc4df3 | qwen3:8b padded component IDs inconsistently (C-010 vs C-10), failing every retry | ID format pinned; code also normalises IDs |
| 2026-12-20 | architecte | 517dbc4df3 | a4c23beb66 | Coverage referenced components it never defined | Phantom references gone; components grew to 17 |
| 2026-12-20 | architecte, extracteur | a4c23beb66, 83b36912e5 | e56783c886, 9026e0de83 | Proposal deliverables (pricing plan, references, CVs) extracted as requirements and designed as components | To measure in the next eval run |
| 2026-12-21 | architecte | e56783c886 | 1dab7b491d | First attempt of every run returned coverage as a dict keyed by requirement ID instead of a list of entries | One-line example of the entry shape; dict coverage gone in 3393ce |
| 2026-12-21 | architecte | 1dab7b491d | e5105a1737 | All 7 technical requirements (residency, performance, availability, model governance) left uncovered in 3393ce while every FR and IR was mapped: no component had a home for them | TR coverage required, with platform components named as examples |
