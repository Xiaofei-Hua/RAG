"""Local model endpoint capabilities shared by the client and benchmark."""

import os
from urllib.parse import urlparse


def local_inference_engine(endpoint: str | None) -> str | None:
    """Identify providers with known local reasoning and output-limit support."""
    try:
        parsed = urlparse(str(endpoint or ""))
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.path.rstrip("/") != "/v1"
        ):
            return None
        port = parsed.port
        engine = os.getenv("LLM_INFERENCE_ENGINE")
        configured = os.getenv("OPENAI_BASE_URL", "").rstrip("/")
        if engine in {"ollama", "llama_cpp"} and str(endpoint).rstrip("/") == configured:
            return engine
        return "ollama" if port == 11434 else None
    except ValueError:
        return None
