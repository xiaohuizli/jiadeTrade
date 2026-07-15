"""Tests for the Codex CLI-backed LLM provider."""

from unittest import mock

import pytest


@pytest.mark.unit
def test_codex_cli_model_defaults_to_gpt_5_6_sol():
    from tradingagents.llm_clients.codex_client import CodexCliChatModel

    assert CodexCliChatModel().model_name == "gpt-5.6-sol"


@pytest.mark.unit
def test_codex_cli_model_invokes_exec_and_reads_last_message(tmp_path):
    from tradingagents.llm_clients.codex_client import CodexCliChatModel

    codex_exe = tmp_path / "codex.exe"
    codex_exe.write_text("", encoding="utf-8")

    def fake_run(args, **kwargs):
        output_path = args[args.index("--output-last-message") + 1]
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write("Codex final answer")
        return mock.Mock(returncode=0, stdout="noisy log", stderr="")

    with mock.patch("subprocess.run", side_effect=fake_run) as run:
        llm = CodexCliChatModel(model_name="gpt-5.6-sol", codex_path=str(codex_exe))
        result = llm.invoke("请分析 000997.SZ")

    args = run.call_args.args[0]
    assert args[:2] == [str(codex_exe), "exec"]
    assert "-m" in args
    assert args[args.index("-m") + 1] == "gpt-5.6-sol"
    assert "-c" in args
    assert args[args.index("-c") + 1] == 'service_tier="fast"'
    assert "--sandbox" in args
    assert args[args.index("--sandbox") + 1] == "read-only"
    assert "--ephemeral" in args
    assert "--output-last-message" in args
    assert "Do not inspect files, run commands" in args[-1]
    assert args[-1].endswith("请分析 000997.SZ")
    assert result == "Codex final answer"


@pytest.mark.unit
def test_codex_cli_model_reports_failed_exec(tmp_path):
    from tradingagents.llm_clients.codex_client import CodexCliChatModel

    codex_exe = tmp_path / "codex.exe"
    codex_exe.write_text("", encoding="utf-8")

    with mock.patch(
        "subprocess.run",
        return_value=mock.Mock(returncode=2, stdout="out", stderr="bad config"),
    ):
        llm = CodexCliChatModel(model_name="gpt-5.6-sol", codex_path=str(codex_exe))
        with pytest.raises(RuntimeError, match="bad config"):
            llm.invoke("hello")
