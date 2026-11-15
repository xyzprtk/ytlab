import json

import pytest

from ytlab.cli import build_parser, main


def test_parser_accepts_both_separators():
    hyphen = build_parser().parse_args(["search-outliers", "mythology"])
    underscore = build_parser().parse_args(["search_outliers", "mythology"])
    assert hyphen.command == "search-outliers"
    assert underscore.command == "search_outliers"


def test_parser_defaults():
    args = build_parser().parse_args(["search-outliers", "mythology"])
    assert args.limit == 20
    assert args.days == 90
    assert args.workers == 4


def test_cache_info_command(tmp_path, capsys):
    assert main(["--cache-dir", str(tmp_path), "cache", "info"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["path"] == str(tmp_path)
    assert payload["files"] == 0


def test_cache_clear_command(tmp_path, capsys):
    (tmp_path / "one.json").write_text("{}")
    assert main(["--cache-dir", str(tmp_path), "cache", "clear"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["cleared"] == 1


def test_empty_query_returns_json_error(tmp_path, capsys):
    assert main(["--cache-dir", str(tmp_path), "search-outliers", ""]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["error"]["type"] == "InputError"


def test_hyphen_alias_dispatches(monkeypatch, tmp_path, capsys):
    class FakeClient:
        def get_video(self, video):
            return {"ids": [video]}

    monkeypatch.setattr("ytlab.cli._client", lambda args: FakeClient())
    assert main(["--cache-dir", str(tmp_path), "get-video", "abc"]) == 0
    assert json.loads(capsys.readouterr().out) == {"ids": ["abc"]}


def test_version_exits_zero():
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_mcp_config_for_opencode(capsys):
    assert main(["mcp-config", "--client", "opencode"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mcp"]["tubelab"]["type"] == "local"
    assert payload["mcp"]["tubelab"]["command"]


def test_mcp_config_remote_for_claude(capsys):
    assert main(
        ["mcp-config", "--client", "claude", "--url", "http://127.0.0.1:8765/mcp"]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mcpServers"]["tubelab"]["url"].endswith("/mcp")
