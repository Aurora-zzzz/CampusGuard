import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, SecretStr, model_validator


ROOT = Path(__file__).resolve().parents[1]


class Routing(BaseModel):
    model_config = {"extra": "forbid"}

    l1_safe_cutoff: float = Field(ge=0, le=1)
    l2_high_conf_cutoff: float = Field(ge=0, le=1)
    l2_uncertain_cutoff: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def ordered(self):
        if self.l2_uncertain_cutoff > self.l2_high_conf_cutoff:
            raise ValueError("inverted L2 confidence thresholds")
        return self


class Config(BaseModel):
    api_key: SecretStr = SecretStr("")
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    timeout_s: float = Field(default=30, gt=0)
    max_concurrency: int = Field(default=6, gt=0)
    thinking_profile: Literal["A", "B"] = "B"
    # Simulation estimate in CNY per million tokens. Configure for the actual provider.
    input_cny_per_million: float = Field(default=2, ge=0)
    output_cny_per_million: float = Field(default=8, ge=0)

    @property
    def thinking_parameters(self) -> dict:
        return {"enable_thinking": False} if self.thinking_profile == "A" else {}

    @property
    def node_max_tokens(self) -> dict[str, int]:
        route, deep = (384, 1024) if self.thinking_profile == "A" else (1024, 2048)
        return {"stage1": route, "stage2": deep, "baseline": deep}

    @classmethod
    def load(cls, root: Path = ROOT):
        values = {}
        env_file = root / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                key, sep, value = line.strip().removeprefix("export ").partition("=")
                if sep and not key.startswith("#"):
                    values[key.strip()] = value.strip().strip("'\"")
        fields = {
            "DEEPSEEK_API_KEY": "api_key", "DEEPSEEK_BASE_URL": "base_url",
            "DEEPSEEK_MODEL": "model", "REQUEST_TIMEOUT_S": "timeout_s",
            "MAX_CONCURRENCY": "max_concurrency",
            "DEEPSEEK_THINKING_PROFILE": "thinking_profile",
            "DEEPSEEK_INPUT_CNY_PER_MILLION": "input_cny_per_million",
            "DEEPSEEK_OUTPUT_CNY_PER_MILLION": "output_cny_per_million",
        }
        aliases = {"DEEPSEEK_API_KEY": "ds_API_KEY", "DEEPSEEK_BASE_URL": "ds_BASE_URL",
                   "DEEPSEEK_MODEL": "ds_MODEL"}
        settings = {}
        for key, field in fields.items():
            alias = aliases.get(key, key)
            value = next((source.get(name) for source in (os.environ, values)
                          for name in (key, alias) if source.get(name)), None)
            if value is not None:
                settings[field] = value
        return cls.model_validate(settings)


def load_policies(root: Path = ROOT):
    def read(name):
        return yaml.safe_load((root / "policies" / name).read_text(encoding="utf-8"))

    return read("rules.yaml"), read("board_rules.yaml")["board_rules"]
