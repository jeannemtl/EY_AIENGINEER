"""Step 26 (part 1): load the single config file that holds model, sampling, loop caps and retry limits.

Moved ahead of its plan position because the agent loop (step 8) and the stage
retries (step 10) read their caps from here.
"""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

from rfp_agent.trace import Pricing


@dataclass(frozen=True)
class ModelConfig:
    provider: str = "ollama"
    name: str = "qwen3:8b"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.0
    seed: int = 42
    num_ctx: int = 16384
    max_output_tokens: int = 8192
    timeout_s: int = 300
    think: bool = False


@dataclass(frozen=True)
class JudgeConfig:
    name: str = "llama3.1:8b"
    temperature: float = 0.0


@dataclass(frozen=True)
class EmbeddingsConfig:
    name: str = "nomic-embed-text"


@dataclass(frozen=True)
class EvalConfig:
    match_threshold: float = 0.80
    borderline_threshold: float = 0.65


@dataclass(frozen=True)
class LoopConfig:
    max_iterations: int = 8
    max_tool_calls: int = 12
    tools_enabled: bool = True
    check_nudge: bool = False


@dataclass(frozen=True)
class ValidationConfig:
    max_retries: int = 2


@dataclass(frozen=True)
class RevisionConfig:
    max_rounds: int = 1


@dataclass(frozen=True)
class PathsConfig:
    input: str = "inputs/rfp_brief.md"
    outputs: str = "outputs"
    prompts: str = "prompts"


@dataclass(frozen=True)
class TraceConfig:
    debug: bool = False


@dataclass(frozen=True)
class Config:
    model: ModelConfig = field(default_factory=ModelConfig)
    judge: JudgeConfig = field(default_factory=JudgeConfig)
    embeddings: EmbeddingsConfig = field(default_factory=EmbeddingsConfig)
    eval: EvalConfig = field(default_factory=EvalConfig)
    loop: LoopConfig = field(default_factory=LoopConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    revision: RevisionConfig = field(default_factory=RevisionConfig)
    pricing: Pricing = field(default_factory=Pricing)
    paths: PathsConfig = field(default_factory=PathsConfig)
    trace: TraceConfig = field(default_factory=TraceConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def override(self, section: str, **values: Any) -> "Config":
        """Return a copy with some values changed, e.g. cfg.override("loop", tools_enabled=False)."""
        return replace(self, **{section: replace(getattr(self, section), **values)})

    def validate(self) -> "Config":
        errors = []
        if self.loop.max_iterations < 1:
            errors.append("loop.max_iterations must be >= 1")
        if self.loop.max_tool_calls < 0:
            errors.append("loop.max_tool_calls must be >= 0")
        if self.validation.max_retries < 0:
            errors.append("validation.max_retries must be >= 0")
        if self.revision.max_rounds < 0:
            errors.append("revision.max_rounds must be >= 0")
        if not 0.0 <= self.model.temperature <= 2.0:
            errors.append("model.temperature must be between 0 and 2")
        if self.model.max_output_tokens < 256:
            errors.append("model.max_output_tokens must be >= 256")
        if self.model.num_ctx < 2048:
            errors.append("model.num_ctx must be >= 2048")
        if self.judge.name == self.model.name:
            errors.append("judge.name must differ from model.name (step 20a: judge on a different model)")
        if not 0 < self.eval.borderline_threshold <= self.eval.match_threshold <= 1:
            errors.append("eval thresholds must satisfy 0 < borderline_threshold <= match_threshold <= 1")
        if errors:
            raise ValueError("Invalid config: " + "; ".join(errors))
        return self


_SECTIONS = {
    "model": ModelConfig,
    "judge": JudgeConfig,
    "embeddings": EmbeddingsConfig,
    "eval": EvalConfig,
    "loop": LoopConfig,
    "validation": ValidationConfig,
    "revision": RevisionConfig,
    "pricing": Pricing,
    "paths": PathsConfig,
    "trace": TraceConfig,
}


def load_config(path: str | Path = "config.toml") -> Config:
    """Read config.toml. Unknown sections or keys are errors, so a typo can't silently fall back to a default."""
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    unknown = set(raw) - set(_SECTIONS)
    if unknown:
        raise ValueError(f"Unknown config sections: {sorted(unknown)}")
    built = {}
    for name, cls in _SECTIONS.items():
        values = raw.get(name, {})
        allowed = set(cls.__dataclass_fields__)
        bad = set(values) - allowed
        if bad:
            raise ValueError(f"Unknown keys in [{name}]: {sorted(bad)}")
        built[name] = cls(**values)
    return Config(**built).validate()
