"""Configuration read from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    engine: str = "ctextcore"  # MZANSI_ENGINE: "ctextcore" or "fake"
    ctextcore_memory: str = "4G"  # MZANSI_CTEXTCORE_MEMORY: Java heap size
    ctextcore_port: int = 8079  # MZANSI_CTEXTCORE_PORT: port of the local ctextcore server

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        defaults = cls()
        return cls(
            engine=env.get("MZANSI_ENGINE", defaults.engine).strip().lower(),
            ctextcore_memory=env.get("MZANSI_CTEXTCORE_MEMORY", defaults.ctextcore_memory),
            ctextcore_port=int(env.get("MZANSI_CTEXTCORE_PORT", defaults.ctextcore_port)),
        )
