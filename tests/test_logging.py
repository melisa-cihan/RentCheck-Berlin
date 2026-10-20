import json

import structlog

from mietcheck.logging_config import configure_logging


def test_json_logs(capsys) -> None:  # type: ignore[no-untyped-def]
    configure_logging(json_logs=True)
    structlog.get_logger("t").info("collector.started", portal="fake")
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["event"] == "collector.started" and line["level"] == "info" and "timestamp" in line


def test_console_logs(capsys) -> None:  # type: ignore[no-untyped-def]
    configure_logging(json_logs=False)
    structlog.get_logger("t").warning("something")
    assert "something" in capsys.readouterr().out
