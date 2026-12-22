# Prompt notes

Why each prompt in this folder is written the way it is.

## All prompts

- Each prompt is a file in this folder.
- Each prompt's version is a hash of its file, written into every LLM call in the trace and into every `summary.json`.
- Each agent has one role and one job, so its prompt stays short enough for an 8B model.
- The output shape is enforced by a Pydantic schema, not only described in the prompt.
- Each prompt tells the model what a program will check, which makes it more careful.
- Each prompt ends with a numbered method: read, look up, draft, self-check with a tool, fix, answer.
- The numbered method names the self-check tools, so the model actually calls them.
- Each prompt ends with "JSON only, no other text".

## extracteur.md

- Functional and technical requirements are told apart by a test question (what it does vs how it is built or run).
- Each requirement holds one obligation.
- Priority is read from the RFP's own verbs: must or shall, should, may.
- Implicit requirements need a rationale, because inferred items are where invention happens.
- Each ambiguity comes with the question to send the client.
- Rules about the proposal document itself (page limits, CVs, references) are out of scope.

## architecte.md

- The requirements arrive as JSON, so their IDs stay exact.
- Every requirement ID must be mapped exactly once, and `find_uncovered_requirements` checks it.
- The approach has 6 to 12 components with concrete, standard choices.
- Component IDs follow one format (C- plus two digits).
- Coverage may only reference components that are defined.
- In a revision round, the agent gets the blocking gaps and is told to keep what works.

## critique.md

- The Critique calls `check_coverage` first, so its risks start from facts.
- Every risk cites requirement or component IDs.
- The Critique checks the RFP's wording before calling something a gap.
- The Critique may report no blocking gaps, so it does not invent problems.

## baseline.md

- The baseline asks for the same content in one prompt, with no tools and no method.
- The comparison therefore measures the agent design, not a weaker prompt.

## judge.md

- The judge scores five dimensions from 1 to 5, with each level described.
- The judge is told not to reward length.
- The judge writes one sentence to justify each score.
- The judge runs on a different model family from the agents.

## Messages the code sends mid-run

- When the tool budget runs out, the code says "give your final answer now as JSON".
- When the answer is not JSON, the code asks for only the JSON object.
- When validation fails, the code sends the exact errors and asks for the complete corrected JSON.
- When a tool call repeats, the code says the result is unchanged, which breaks a common loop.

## Change log

- 2026-12-20, architecte (ca8a7e7da4 → 517dbc4df3): the component ID format was pinned because IDs were padded inconsistently (C-010 vs C-10).
- 2026-12-20, architecte (517dbc4df3 → a4c23beb66): coverage was limited to defined components because it referenced components that did not exist.
- 2026-12-20, architecte and extracteur (a4c23beb66, 83b36912e5 → e56783c886, 9026e0de83): proposal deliverables (pricing plan, references, CVs) were put out of scope because they were extracted as requirements.
- 2026-12-21, architecte (e56783c886 → 1dab7b491d): a one-line example of a coverage entry was added because coverage came back as a dict instead of a list.
- 2026-12-21, architecte (1dab7b491d → e5105a1737): technical requirements were made mandatory to cover because all seven were left uncovered in run 3393ce.
