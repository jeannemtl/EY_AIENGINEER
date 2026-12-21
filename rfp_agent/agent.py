"""Steps 4 and 8: the hand-written agent loop, instantiated once per role.

One Agent class serves the Extracteur, Architecte and Critique; each instance gets its
own system prompt, prompt version, tools and output schema (an AgentSpec).

The loop (step 8):
  1. send the conversation and the tool declarations to the model;
  2. if the model asks for tools, run each through the registry, append the results
     as tool messages, and go back to 1;
  3. if the model answers without asking for tools, that answer is the final output.

Caps, so a confused model can't loop forever or run up cost:
  - max_iterations: on the last allowed turn the tools are withheld and the output
    schema is enforced, so the agent must answer. A loop_cutoff event is traced.
  - max_tool_calls: once the budget is spent, further tool requests get a "budget
    exhausted, answer now" result and the next turn is a forced final answer.
  - repeated calls: an identical tool call (same name and arguments) is not re-run;
    the model is told it already has that result. This breaks the most common local
    model loop, asking the same question over and over.

If an agent has a check tool (its validator) and answers without ever calling it, the
loop asks once for the draft to be checked first (a tool_nudge event). Small local models
tend to skip tools the prompt only recommends; this keeps the check inside the loop.

If the model stops calling tools but its answer isn't JSON, one extra turn asks for
the answer again with the schema enforced (constrained decoding). Schema enforcement
is not used while tools are on offer, because constraining the output to the schema
would stop the model from calling tools at all.

If a schema-constrained call fails on the server side, the loop falls back to plain JSON
mode, then gives up on constraining and returns what it has, so the stage's normal retry
takes over instead of the whole run crashing. Each fallback is traced.

Validating the final JSON against the Pydantic contract happens in the stage runner
(step 10), not here: the loop's job ends at "the agent produced an answer".
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from rfp_agent.config import LoopConfig
from rfp_agent.llm import LLMClient, LLMError, LLMResponse
from rfp_agent.tools import ToolRegistry
from rfp_agent.trace import Stopwatch, Tracer

FORCE_FINAL_NOTE = "Tool budget exhausted. Do not call more tools; give your final answer now as JSON."
CHECK_NOTE = ("Before giving your final answer, call {tool} on your draft and fix anything it reports. "
              "Then reply with the final JSON object only.")
REFORMAT_NOTE = "Your last message was not valid JSON. Reply again with only the final JSON object, matching the schema."


@dataclass(frozen=True)
class AgentSpec:
    name: str
    system_prompt: str
    prompt_version: str
    tools: ToolRegistry = field(default_factory=ToolRegistry)
    output_schema: dict[str, Any] | None = None  # JSON schema of the final answer
    check_tool: str | None = None  # tool the agent must call before its final answer (asked once)


@dataclass
class AgentResult:
    content: str
    stop_reason: str  # "final" | "max_iterations" | "max_tool_calls"
    iterations: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    messages: list[dict[str, Any]]


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except (json.JSONDecodeError, TypeError):
        return False


class Agent:
    def __init__(self, spec: AgentSpec, client: LLMClient, tracer: Tracer, loop: LoopConfig):
        self.spec = spec
        self.client = client
        self.tracer = tracer
        self.loop = loop

    def _call(self, messages, iteration: int, tools, fmt) -> LLMResponse:
        resp = self.client.chat(messages, tools=tools, format=fmt)
        self.tracer.llm_call(
            agent=self.spec.name,
            prompt_version=self.spec.prompt_version,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            latency_ms=resp.latency_ms,
            tools_requested=[c.name for c in resp.tool_calls],
            iteration=iteration,
            model=resp.model or None,
            messages=messages if self.tracer.debug else None,
            response=resp.as_message() if self.tracer.debug else None,
        )
        return resp

    def _call_constrained(self, messages, iteration: int, fmt) -> LLMResponse | None:
        """A no-tools call with the output constrained to `fmt`, degrading gracefully if the server fails."""
        for attempt_fmt in (fmt, "json"):
            try:
                return self._call(messages, iteration, tools=None, fmt=attempt_fmt)
            except LLMError as e:
                self.tracer.event(agent=self.spec.name, event="format_fallback",
                                  failed_format="schema" if attempt_fmt is fmt else "json", error=str(e)[:200])
        return None

    def run(self, user_message: str, history: list[dict[str, Any]] | None = None,
            force_final: bool = False) -> AgentResult:
        """Run the loop. `history` lets a stage retry continue the same conversation with feedback.
        `force_final` skips tools and answers in one schema-constrained turn (used for retries that
        only need the output reshaped, such as invalid JSON or schema errors)."""
        messages = history or [{"role": "system", "content": self.spec.system_prompt}]
        messages.append({"role": "user", "content": user_message})

        tools_on = self.loop.tools_enabled and len(self.spec.tools) > 0
        tool_calls_used = 0
        seen: dict[str, str] = {}  # (name, args) -> result content, to short-circuit repeats
        in_tok = out_tok = 0
        stop_reason = "final"
        content = ""
        iteration = 0
        constrained_failed = False
        tools_called: set[str] = set()
        nudged = False

        while iteration < self.loop.max_iterations:
            iteration += 1
            last_turn = iteration == self.loop.max_iterations
            offer_tools = tools_on and not force_final and not last_turn and tool_calls_used < self.loop.max_tool_calls
            if tools_on and last_turn and stop_reason == "final":
                stop_reason = "max_iterations"
                self.tracer.event(agent=self.spec.name, event="loop_cutoff", reason="max_iterations",
                                  iteration=iteration, tool_calls=tool_calls_used)
            if offer_tools or self.spec.output_schema is None:
                resp = self._call(messages, iteration,
                                  tools=self.spec.tools.declarations() if offer_tools else None, fmt=None)
            else:
                resp = self._call_constrained(messages, iteration, self.spec.output_schema)
                if resp is None:  # server could not constrain; let the stage retry
                    content, constrained_failed = "", True
                    break
            in_tok += resp.input_tokens
            out_tok += resp.output_tokens
            messages.append(resp.as_message())

            if not resp.tool_calls or not offer_tools:
                check = self.spec.check_tool
                if offer_tools and self.loop.check_nudge and check and check not in tools_called and not nudged:
                    # The model answered without checking its draft: ask once, then let it continue.
                    nudged = True
                    self.tracer.event(agent=self.spec.name, event="tool_nudge", tool=check, iteration=iteration)
                    messages.append({"role": "user", "content": CHECK_NOTE.format(tool=check)})
                    continue
                content = resp.content
                break

            for call in resp.tool_calls:
                if tool_calls_used >= self.loop.max_tool_calls:
                    if stop_reason == "final":
                        stop_reason = "max_tool_calls"
                        self.tracer.event(agent=self.spec.name, event="loop_cutoff", reason="max_tool_calls",
                                          iteration=iteration, tool_calls=tool_calls_used)
                    messages.append({"role": "tool", "tool_name": call.name, "content": FORCE_FINAL_NOTE})
                    continue
                tool_calls_used += 1
                tools_called.add(call.name)
                key = call.name + json.dumps(call.arguments, sort_keys=True, default=str)
                if key in seen:
                    self.tracer.event(agent=self.spec.name, event="repeated_tool_call", tool=call.name,
                                      arguments=call.arguments)
                    messages.append({"role": "tool", "tool_name": call.name,
                                     "content": "You already called this tool with these arguments. "
                                                "The result is unchanged: " + seen[key]})
                    continue
                with Stopwatch() as sw:
                    result = self.spec.tools.dispatch(call.name, call.arguments)
                args = call.arguments if isinstance(call.arguments, dict) else {"_raw": call.arguments}
                self.tracer.tool_call(agent=self.spec.name, tool=call.name, arguments=args,
                                      latency_ms=sw.ms, ok=result.ok, error=result.error)
                if result.ok:
                    seen[key] = result.content
                messages.append({"role": "tool", "tool_name": call.name, "content": result.content})

        # Final answer given in prose rather than JSON: one constrained re-ask.
        if self.spec.output_schema is not None and not _is_json(content) and not constrained_failed:
            self.tracer.event(agent=self.spec.name, event="format_enforced", iteration=iteration + 1)
            messages.append({"role": "user", "content": REFORMAT_NOTE})
            iteration += 1
            resp = self._call_constrained(messages, iteration, self.spec.output_schema)
            if resp is not None:
                in_tok += resp.input_tokens
                out_tok += resp.output_tokens
                messages.append(resp.as_message())
                content = resp.content

        return AgentResult(content, stop_reason, iteration, tool_calls_used, in_tok, out_tok, messages)
