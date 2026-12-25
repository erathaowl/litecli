import logging
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from prompt_toolkit.document import Document
from prompt_toolkit.history import FileHistory, InMemoryHistory
from prompt_toolkit.output import DummyOutput

from litecli.main import LiteCli, cli
from litecli.packages import special
from litecli.sqlexecute import SQLExecute

SECRET = "  ü'\"🔐 secret\t "


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.delenv("LITECLI_PASSWORD", raising=False)
    path = tmp_path / "config"
    path.write_text(
        f"[main]\nlog_level = DEBUG\nlog_file = {tmp_path}/logs/debug\naudit_log = {tmp_path}/audit\nhistory_file = {tmp_path}/history\n"
    )
    logger = logging.getLogger("litecli")
    level, handlers = logger.level, logger.handlers[:]
    yield str(path)
    for handler in logger.handlers[:]:
        if handler not in handlers:
            logger.removeHandler(handler)
            handler.close()
    logger.setLevel(level)


@pytest.mark.parametrize("encrypted", [False, True])
@pytest.mark.parametrize("flag", [None, "--private", "--no-private"])
def test_private_defaults(tmp_path, config, monkeypatch, encrypted, flag):
    private = encrypted if flag is None else flag == "--private"
    args = ["--liteclirc", config, str(tmp_path / "data.db"), "-e", "SELECT 'query_sentinel' AS value"]
    if encrypted:
        pytest.importorskip("sqlcipher3.dbapi2")
        args.append("-E")
    if flag:
        args.append(flag)
    monkeypatch.setenv("LITECLI_PASSWORD", SECRET)
    with patch("click.prompt", side_effect=AssertionError("Unexpected password prompt")):
        result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert result.stdout == "value\nquery_sentinel\n"
    assert os.environ.get("LITECLI_PASSWORD") == (None if encrypted else SECRET)
    assert (tmp_path / "logs").exists() is not private
    assert (tmp_path / "audit").exists() is not private
    assert SECRET not in result.output
    if not private:
        debug = (tmp_path / "logs/debug").read_text()
        assert "query_sentinel" in debug
        assert SECRET not in debug + (tmp_path / "audit").read_text()


@pytest.mark.parametrize("flag", ["--private", "-E"])
def test_logfile_conflict_before_file_creation(tmp_path, flag):
    args = ["--logfile", str(tmp_path / "record"), flag, "--liteclirc", str(tmp_path / "config"), str(tmp_path / "data")]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 2
    assert "--logfile cannot be used in private mode" in result.output
    assert not list(tmp_path.iterdir())


def test_explicit_logfile_non_private(tmp_path, config):
    report = tmp_path / "queries.log"
    args = ["--liteclirc", config, "--no-private", "--logfile", str(report), ":memory:", "-e", "SELECT 1"]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert report.exists()
    assert not (tmp_path / "audit").exists()


@pytest.mark.parametrize("encrypted", [False, True])
@pytest.mark.parametrize("private", [True, False])
def test_interactive_history_and_exports(tmp_path, config, private, encrypted):
    if encrypted:
        pytest.importorskip("sqlcipher3.dbapi2")
    history_path = tmp_path / "history"
    FileHistory(str(history_path)).append_string("old_sentinel")
    original = history_path.read_bytes()
    export = tmp_path / "export"
    recording = tmp_path / "recording"
    app = LiteCli(liteclirc=config, private=private)
    app.connect(str(tmp_path / "interactive.db") if encrypted else ":memory:", encrypted=encrypted, password=SECRET if encrypted else None)
    query = "SELECT 'current_sentinel' AS value"
    commands = [f".once {export}", query, f"tee {recording}", "SELECT missing_sentinel", "SELECT 1"]
    with patch("litecli.main.PromptSession") as session, patch("litecli.main.FileHistory", wraps=FileHistory) as file_history:
        session.return_value.output = DummyOutput()
        session.return_value.prompt.side_effect = [*commands, EOFError()]
        app.run_cli()
        thread = app.completion_refresher._completer_thread
        if thread:
            thread.join(10)
        options = session.call_args.kwargs
        history = options["history"]
        history.append_string(query)
        suggestion = options["auto_suggest"].get_suggestion(SimpleNamespace(history=history), Document("SELECT 'curr"))
        assert suggestion.text == "ent_sentinel' AS value"
        assert query in history.get_strings()
        assert app.get_last_query() == "SELECT 1"
        assert "current_sentinel" in export.read_text()
        if private:
            file_history.assert_not_called()
            assert isinstance(history, InMemoryHistory)
            assert history_path.read_bytes() == original
            assert not recording.exists()
            assert not (tmp_path / "logs").exists()
            assert app.logfile is None
        else:
            assert isinstance(history, FileHistory)
            assert b"current_sentinel" in history_path.read_bytes()
            assert "missing_sentinel" in recording.read_text()
            assert app.logfile
            app.logfile.close()
            assert "current_sentinel" in (tmp_path / "audit").read_text()
            for path in (history_path, recording, tmp_path / "audit", tmp_path / "logs/debug"):
                assert SECRET.strip() not in path.read_text()
        assert SECRET.strip() not in repr(app.query_history)
    special.unset_once_if_written()


def test_private_after_normal_session(tmp_path, config, caplog):
    normal = LiteCli(liteclirc=config)
    debug = tmp_path / "logs/debug"
    tee = tmp_path / "tee"
    special.execute(None, f"tee {tee}")
    caplog.clear()
    before = debug.read_bytes()
    try:
        with (
            patch("litecli.main.ensure_dir_exists") as mkdir,
            patch("litecli.main.dir_path_exists") as validate,
            patch("logging.FileHandler") as handler,
            patch("litecli.main.PromptSession") as session,
        ):
            db = SQLExecute(str(tmp_path / "test.db"))
            app = LiteCli(db, liteclirc=config, private=True)
            session.return_value.output = DummyOutput()
            session.return_value.prompt.side_effect = ["CREATE TABLE secret_table(secret_column)", ".tables", ".open", EOFError()]
            app.run_cli()
            thread = app.completion_refresher._completer_thread
            if thread:
                thread.join(10)
            assert "secret_table" in app.completer.all_completions
            assert "secret_column" in app.completer.all_completions
            with pytest.raises(RuntimeError, match="Session recording is disabled"):
                list(db.run(f".output {tmp_path}/blocked"))
            assert not (tmp_path / "blocked").exists()
            mkdir.assert_not_called()
            validate.assert_not_called()
            handler.assert_not_called()
        assert not (tmp_path / "history").exists()
        assert debug.read_bytes() == before
        assert not (tmp_path / "audit").read_bytes()
        assert not tee.read_bytes()
        assert not [record for record in caplog.records if record.name.startswith("litecli")]
        normal.logger.debug("normal_sentinel")
        assert "normal_sentinel" in debug.read_text()
    finally:
        special.close_tee()
        if normal.logfile:
            normal.logfile.close()


@pytest.mark.parametrize("flag", ["--private", "--no-private"])
def test_environment_authentication(tmp_path, config, flag):
    pytest.importorskip("sqlcipher3.dbapi2")
    path = tmp_path / "data.db"
    args = ["-E", flag, "--liteclirc", config, str(path)]
    runner = CliRunner()
    with patch("click.prompt", side_effect=AssertionError("Unexpected password prompt")) as prompt:
        empty = runner.invoke(cli, args, env={"LITECLI_PASSWORD": ""})
        assert empty.exit_code == 1 and "empty" in empty.output
        assert not path.exists()
        create = runner.invoke(cli, [*args, "-e", "CREATE TABLE users(name)"], env={"LITECLI_PASSWORD": SECRET})
        assert create.exit_code == 0
        db = SQLExecute(str(path), key=SECRET, private=True)
        assert db.conn is not None
        assert list(db.tables()) == [("users",)]
        db.conn.close()
        wrong = runner.invoke(cli, args, env={"LITECLI_PASSWORD": SECRET.strip()})
        assert wrong.exit_code == 1 and "Invalid password" in wrong.output
        failed = runner.invoke(cli, [*args, "-e", "SELECT missing_sentinel"], env={"LITECLI_PASSWORD": SECRET})
        assert failed.exit_code == 1 and "missing_sentinel" in failed.output
        prompt.assert_not_called()
    for result in (empty, create, wrong, failed):
        assert SECRET.strip() not in result.output + str(result.exception)
    for name in ("logs/debug", "audit", "history"):
        file = tmp_path / name
        if flag == "--private":
            assert not file.exists()
        elif file.exists():
            assert SECRET.strip() not in file.read_text()


def test_environment_reconnect_and_switch(tmp_path, config, monkeypatch):
    pytest.importorskip("sqlcipher3.dbapi2")
    first, second = tmp_path / "one.db", tmp_path / "two.db"
    monkeypatch.setenv("LITECLI_PASSWORD", SECRET)

    def check_session(app, query):
        assert "LITECLI_PASSWORD" not in os.environ
        child = subprocess.check_output([sys.executable, "-c", "import os; print('LITECLI_PASSWORD' in os.environ)"])
        assert child.strip() == b"False"
        db = app.sqlexecute
        list(db.run(query))
        db.connect()
        list(db.run(".open"))
        thread = app.completion_refresher._completer_thread
        if thread:
            thread.join(10)
        assert "users" in app.completer.all_completions
        assert "name" in app.completer.all_completions
        with patch("click.prompt", return_value="different") as prompt:
            list(db.run(f".open {second}"))
            assert prompt.call_count == 2
        thread = app.completion_refresher._completer_thread
        if thread:
            thread.join(10)

    with patch.object(LiteCli, "run_query", check_session):
        result = CliRunner().invoke(cli, ["--liteclirc", config, "-E", str(first), "-e", "CREATE TABLE users(name)"])
    assert result.exit_code == 0, result.exception
    assert SECRET not in result.output


def test_no_terminal(tmp_path, config):
    pytest.importorskip("sqlcipher3.dbapi2")
    args = [sys.executable, "-m", "litecli.main", "--liteclirc", config, "-E", str(tmp_path / "test.db"), "--csv"]
    sql = "SELECT 'pipe_sentinel' AS value;"
    missing = subprocess.run(args, input=sql, text=True, capture_output=True, start_new_session=True, timeout=15, check=False)
    assert missing.returncode == 1
    assert "Set LITECLI_PASSWORD or use an interactive terminal" in missing.stderr
    assert not missing.stdout
    with (tmp_path / "export.csv").open("w") as export:
        result = subprocess.run(
            args,
            input=sql,
            text=True,
            stdout=export,
            stderr=subprocess.PIPE,
            start_new_session=True,
            env={**os.environ, "LITECLI_PASSWORD": SECRET},
            timeout=15,
            check=True,
        )
    assert result.returncode == 0, result.stderr
    assert SECRET not in result.stderr
    assert (tmp_path / "export.csv").read_text() == '"value"\n"pipe_sentinel"\n'
