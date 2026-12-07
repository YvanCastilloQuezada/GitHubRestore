from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_E2B_MODEL = "/home/arki/ARE-AI-MODEL-LAB-C5.1-GIT/models/gemma-4-E2B-it-S-TS-Q4_K_S.gguf"
DEFAULT_CODER_MODEL = "/home/arki/ARE-AI-MODEL-LAB-C5.1-GIT/models/gemma-4-12B-coder-fable5-composer2.5-IQ4_XS.gguf"

@dataclass(frozen=True)
class CopilotConfig:
    conversational_base_url: str = "http://127.0.0.1:11801/v1"
    conversational_model: str = DEFAULT_E2B_MODEL
    coder_base_url: str = "http://127.0.0.1:11800/v1"
    coder_model: str = DEFAULT_CODER_MODEL
    database: Path = Path.home() / ".local/share/are/continuity.sqlite3"
    timeout_seconds: float = 180.0
    max_response_bytes: int = 8_000_000
    history_events: int = 40
    max_history_messages: int = 20
    authorized_roots: tuple[str, ...] = ("/home/arki/ARE-RECOVERY-WORKSPACE",)

    @classmethod
    def from_env(cls) -> "CopilotConfig":
        return cls(
            conversational_base_url=os.getenv("ARE_COPILOT_E2B_URL", "http://127.0.0.1:11801/v1"),
            conversational_model=os.getenv("ARE_COPILOT_E2B_MODEL", DEFAULT_E2B_MODEL),
            coder_base_url=os.getenv("ARE_COPILOT_CODER_URL", "http://127.0.0.1:11800/v1"),
            coder_model=os.getenv("ARE_COPILOT_CODER_MODEL", DEFAULT_CODER_MODEL),
            database=Path(os.getenv("ARE_CONTINUITY_DB", str(Path.home() / ".local/share/are/continuity.sqlite3"))).expanduser(),
            timeout_seconds=float(os.getenv("ARE_COPILOT_TIMEOUT", "180")),
            authorized_roots=tuple(
                item.strip()
                for item in os.getenv(
                    "ARE_COPILOT_AUTHORIZED_ROOTS",
                    "/home/arki/ARE-RECOVERY-WORKSPACE",
                ).split(os.pathsep)
                if item.strip()
            ),
        )
