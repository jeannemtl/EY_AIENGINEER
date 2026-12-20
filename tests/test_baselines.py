import json

from eval.baselines import configurations, run_single_prompt
from rfp_agent.config import Config
from rfp_agent.llm import LLMResponse, ScriptedClient
from tests.test_pipeline import APPROACH, REQS, RISKS


def test_single_prompt_baseline_is_one_call_without_tools(tmp_path):
    client = ScriptedClient([LLMResponse(content=json.dumps({"requirements": REQS, "approach": APPROACH,
                                                             "risks": RISKS}))])
    summary, run_dir = run_single_prompt(Config(), client, str(tmp_path))
    assert len(client.requests) == 1 and client.requests[0]["tools"] is None
    assert client.requests[0]["format"]["required"] == ["requirements", "approach", "risks"]
    assert summary.prompt_versions.keys() == {"baseline"}
    assert (run_dir / "summary.json").exists() and (run_dir / "trace.jsonl").exists()


def test_no_tools_configuration_never_offers_tools(tmp_path):
    client = ScriptedClient([LLMResponse(content=json.dumps(x)) for x in (REQS, APPROACH, RISKS)])
    configurations(Config(), client, str(tmp_path))["no_tools"]()
    assert len(client.requests) == 3 and all(r["tools"] is None for r in client.requests)


def test_three_configurations():
    assert set(configurations(Config(), ScriptedClient([]), "x")) == {"full", "no_tools", "single_prompt"}
