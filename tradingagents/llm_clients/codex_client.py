"""Minimal subprocess client for the authenticated Codex CLI."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

DEFAULT_CODEX_MODEL = "gpt-5.6-sol"
DEFAULT_CODEX_SERVICE_TIER = "fast"
CODEX_BACKEND_PREAMBLE = """You are the LLM backend for TradingAgents.
Do not inspect files, run commands, browse, edit the workspace, or call tools.
Treat the following content as the complete model prompt from the host application.
Produce only the assistant response requested by the prompt. Use only source data
included in the prompt and state material data limitations briefly.
"""


def _default_codex_path() -> str:
    configured = os.environ.get("TRADINGAGENTS_CODEX_CLI_PATH")
    if configured:
        return configured
    sandbox_bin = Path.home() / ".codex" / ".sandbox-bin" / "codex.exe"
    if sandbox_bin.exists():
        return str(sandbox_bin)
    return shutil.which("codex") or "codex"


class CodexCliChatModel:
    """Compatibility-named, dependency-free wrapper around ``codex exec``."""

    def __init__(
        self,
        *,
        model_name: str = DEFAULT_CODEX_MODEL,
        codex_path: str | None = None,
        service_tier: str | None = None,
        timeout: float = 600.0,
    ) -> None:
        self.model_name = model_name
        self.codex_path = codex_path or _default_codex_path()
        self.service_tier = service_tier or os.environ.get(
            "TRADINGAGENTS_CODEX_SERVICE_TIER", DEFAULT_CODEX_SERVICE_TIER
        )
        self.timeout = timeout

    def invoke(self, prompt: str) -> str:
        return self._exec_codex(str(prompt))

    def _exec_codex(self, prompt: str) -> str:
        backend_prompt = f"{CODEX_BACKEND_PREAMBLE}\n=== TradingAgents prompt ===\n{prompt}"
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".txt", delete=False
        ) as handle:
            output_path = Path(handle.name)
        try:
            completed = subprocess.run(
                [
                    self.codex_path,
                    "exec",
                    "-c",
                    f'service_tier="{self.service_tier}"',
                    "-m",
                    self.model_name,
                    "--color",
                    "never",
                    "--sandbox",
                    "read-only",
                    "--ephemeral",
                    "--skip-git-repo-check",
                    "--output-last-message",
                    str(output_path),
                    backend_prompt,
                ],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
            )
            if completed.returncode != 0:
                detail = (completed.stderr or completed.stdout or "").strip()
                raise RuntimeError(
                    f"Codex CLI exited with status {completed.returncode}: {detail}"
                )
            try:
                text = output_path.read_text(encoding="utf-8").strip()
            except FileNotFoundError as exc:
                raise RuntimeError("Codex CLI did not write --output-last-message") from exc
            if not text:
                detail = (completed.stderr or completed.stdout or "").strip()
                raise RuntimeError(f"Codex CLI returned an empty response: {detail}")
            return text
        finally:
            output_path.unlink(missing_ok=True)
