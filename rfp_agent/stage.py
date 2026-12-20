"""Step 10: run one agent stage, validate its output, retry this stage only on failure.

  1. run the agent;
  2. parse its final answer as JSON and validate it against the stage's Pydantic contract;
  3. optionally run an extra check on the valid output (the Extracteur's is the
     step 9a anchor check);
  4. on failure, send the error back to the same agent in the same conversation and try
     again, up to max_retries times. Each retry is traced as a validation_retry event.
     Retries for invalid JSON or schema errors are a single schema-constrained turn with no
     tools, so wrong keys and prose answers cannot recur; retries for the extra check keep
     the tools.

If the output never passes the schema, the stage fails (StageFailed) and the pipeline
stops: nothing downstream can work without a valid contract. If it passes the schema
but the extra check still fails after the last retry, the stage returns the output with
the unresolved issues listed, and the caller decides what to do (the Extracteur stage
drops ungrounded items).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from rfp_agent.agent import Agent

T = TypeVar("T", bound=BaseModel)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class StageFailed(RuntimeError):
    pass


@dataclass
class StageResult(Generic[T]):
    output: T
    attempts: int
    unresolved: str | None = None  # extra-check feedback still failing after the last retry


def parse_json(text: str) -> object:
    """Parse the agent's answer, tolerating markdown code fences and text around the JSON object."""
    cleaned = _FENCE.sub("", text.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(cleaned[start : end + 1])


def _schema_errors(e: ValidationError) -> str:
    lines = [f"- {'.'.join(str(p) for p in err['loc']) or '(root)'}: {err['msg']}" for err in e.errors()[:20]]
    return "\n".join(lines)


def run_stage(
    agent: Agent,
    user_message: str,
    contract: type[T],
    max_retries: int,
    check: Callable[[T], str | None] | None = None,
) -> StageResult[T]:
    """`check` returns None when the output is fine, or feedback text for the agent when it isn't."""
    tracer, name = agent.tracer, agent.spec.name
    result = agent.run(user_message)
    for attempt in range(1, max_retries + 2):
        try:
            output = contract.model_validate(parse_json(result.content))
        except json.JSONDecodeError as e:
            problem, feedback = "invalid_json", f"Your answer was not valid JSON ({e}). Reply with only the JSON object."
        except ValidationError as e:
            problem = "schema"
            feedback = "Your JSON does not match the required schema:\n" + _schema_errors(e) + \
                       "\nFix these and reply with the complete corrected JSON."
        else:
            issues = check(output) if check else None
            if not issues:
                return StageResult(output, attempt)
            if attempt > max_retries:
                tracer.event(agent=name, event="stage_unresolved", attempts=attempt)
                return StageResult(output, attempt, unresolved=issues)
            problem, feedback = "check", issues + "\nReply with the complete corrected JSON."

        if attempt > max_retries:
            tracer.event(agent=name, event="stage_failed", attempts=attempt, problem=problem)
            raise StageFailed(f"{name}: no valid output after {attempt} attempts ({problem})")
        tracer.event(agent=name, event="validation_retry", attempt=attempt, problem=problem)
        # Shape problems only need the answer rewritten: one schema-constrained turn, no tools.
        # Check failures (e.g. ungrounded anchors) keep the tools, which they may need to fix.
        result = agent.run(feedback, history=result.messages, force_final=problem in ("invalid_json", "schema"))
    raise AssertionError("unreachable")
