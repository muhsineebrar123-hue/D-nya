from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from world_twin.models.adapters.base import ForcingField, ModelAdapter


@dataclass(frozen=True)
class MadingleyConfig:
    run_dir: Path


class MadingleyAdapter(ModelAdapter):
    name = "madingley"

    def __init__(self, cfg: MadingleyConfig):
        self.cfg = cfg

    def available_fields(self) -> list[str]:
        return []

    def load_field(self, field: str) -> ForcingField:
        raise NotImplementedError(
            f"Madingley adapter is a stub. Implement field mapping for '{field}' from {self.cfg.run_dir}."
        )

