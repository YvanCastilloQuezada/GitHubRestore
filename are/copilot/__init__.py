"""ARE Copilot: local llama.cpp orchestration for Gemma 4."""
from .config import CopilotConfig
from .runtime import CopilotRuntime, CopilotError
from .llama_cpp import LlamaCppClient, LlamaCppError

__all__ = ["CopilotConfig", "CopilotRuntime", "CopilotError", "LlamaCppClient", "LlamaCppError"]
