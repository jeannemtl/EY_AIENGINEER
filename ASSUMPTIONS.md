# Assumptions

## Input

1. The input is a synthetic RFP (`inputs/rfp_brief.md`) for a fictional insurer.
   - Why: no RFP was supplied, and the brief forbids real client data.
2. The RFP is a single Markdown or plain-text file.
   - Why: the brief describes one RFP brief, and Markdown headings give the sections for free.
3. The RFP has headings or numbered sections.
   - Why: every requirement is anchored to a section ID.
4. The RFP fits in half of the 16,384-token context window.
   - Why: the whole RFP goes into the prompt, so no retrieval step is needed.
5. The RFP is in English.
   - Why: the prompts, keyword search and obligation patterns (must, shall, required) are English.
6. The RFP contains implicit needs and deliberate ambiguities.
   - Why: it was written that way so there is something to find.

## Model and environment

7. A local 8B model on Ollama (`qwen3:8b`) is acceptable.
   - Why: the brief rules out paid cloud services, and a local model is free, private and offline.
8. The machine has about 8 GB of free memory.
   - Why: an 8B model needs it.
9. A run may take 35 to 40 minutes.
   - Why: that is the measured time on a laptop with qwen3:8b.
10. Temperature 0 and a fixed seed make runs repeatable enough.
    - Why: they remove most sampling noise; the eval repeats runs to measure what remains.
11. Cost is reported as $0.
    - Why: local inference has no per-token cost; `[pricing]` can show a hosted model's shadow cost.

## Output

12. The reader is a bid team preparing a response.
    - Why: the brief asks for requirements, an approach and risks.
13. Every claim must trace back to a quote in the RFP.
    - Why: traceability makes the output checkable and invented requirements visible.
14. Rules about the proposal document are not requirements of the solution.
    - Why: page limits, CVs and reference lists shape the response, not the system.
15. The approach is a high-level design, not a full architecture.
    - Why: it is one section of a bid, and components, technology choices and coverage are enough to judge fit.
16. One revision round is enough.
    - Why: it catches the serious gaps, and more rounds risk two models arguing.

## Evaluation

17. The ground truth (`eval/ground_truth.json`: 44 requirements, 5 ambiguities) is correct and complete enough to score the agent.
    - Why: it is the only answer key available, and each item cites the RFP section it comes from.
    - The ground truth was drafted by an AI assistant (Claude), the same one that wrote the synthetic RFP.
    - No person labelled the ground truth independently.
    - Recall and precision vs ground truth are measured against this list, so its errors become scoring errors.
    - A real requirement missing from the list makes a correct extraction count as wrong.
    - Grounded precision does not use the list, so it is unaffected.
    - A person should review the list before the recall and precision numbers are trusted.
18. An embedding similarity of 0.80 or more means two requirements are the same.
    - Why: it catches paraphrases that exact matching misses; pairs between 0.65 and 0.80 go to the judge.
19. A judge from another model family (`llama3.1:8b`) is fair enough.
    - Why: a different family limits self-preference, and calibration against hand scores shows how far to trust it.
20. A few runs per configuration are enough to show the variance.
    - Why: each run takes about 40 minutes on an 8B model.

## Scope

21. A command-line tool is enough; no web interface is needed.
    - Why: the brief asks for an agentic app, an eval and observability, and a CLI keeps the repo simple.
22. No authentication, multi-user support or storage beyond files is needed.
    - Why: it is a prototype run by one person.
23. The orchestrator is hand-written, not a framework.
    - Why: every step stays visible and testable (see [DECISIONS.md](DECISIONS.md)).
