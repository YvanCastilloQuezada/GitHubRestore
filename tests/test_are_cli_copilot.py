from are import cli


def test_are_cli_dispatches_copilot_chat(monkeypatch):
    captured = {}

    def fake_run(args):
        captured["command"] = args.copilot_command
        captured["message"] = args.message
        return 17

    monkeypatch.setattr(cli, "run_copilot", fake_run)

    result = cli.main([
        "copilot", "chat", "--message", "Analiza ARE"
    ])

    assert result == 17
    assert captured == {
        "command": "chat",
        "message": "Analiza ARE",
    }


def test_are_cli_dispatches_copilot_code(monkeypatch):
    captured = {}

    def fake_run(args):
        captured["command"] = args.copilot_command
        captured["task"] = args.task
        return 23

    monkeypatch.setattr(cli, "run_copilot", fake_run)

    result = cli.main([
        "copilot", "code", "--task", "Analiza una recuperación"
    ])

    assert result == 23
    assert captured == {
        "command": "code",
        "task": "Analiza una recuperación",
    }
