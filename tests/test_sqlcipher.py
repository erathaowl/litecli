import sqlite3
import sys
from threading import Event
from unittest.mock import Mock, patch

import click
import pytest
from click.testing import CliRunner

from litecli import sqlexecute
from litecli.main import LiteCli, cli, database_password
from litecli.sqlexecute import SQLExecute

PASSWORD = "päss'\";🔐"


@pytest.fixture
def cipher():
    return pytest.importorskip("sqlcipher3.dbapi2")


def test_optional_driver(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "sqlcipher3", None)
    plain = SQLExecute(":memory:")
    assert plain.driver is sqlexecute.sqlite3
    assert plain.cipher_version is None
    assert plain.conn is not None
    plain.conn.close()
    result = CliRunner().invoke(cli, ["-E", str(tmp_path / "test.db")])
    assert result.exit_code == 1
    assert "[sqlcipher]" in result.output
    assert "Database password" not in result.output


@pytest.mark.parametrize(
    "answers, message",
    [([""], "empty"), ([PASSWORD, "other"], "do not match"), ([click.Abort()], "cancelled")],
)
def test_hidden_prompt(tmp_path, answers, message):
    path = tmp_path / "test.db"
    with (
        patch("litecli.main.sqlcipher_driver"),
        patch("click.prompt", side_effect=answers) as prompt,
        pytest.raises((ValueError, RuntimeError), match=message),
    ):
        database_password(str(path))
    assert all(call.kwargs["hide_input"] and call.kwargs["err"] for call in prompt.call_args_list)
    assert not path.exists()


def test_failed_authentication_closes_candidate(tmp_path, caplog):
    driver = Mock()
    candidate = driver.connect.return_value
    candidate.set_key.side_effect = ValueError(PASSWORD)
    with patch("litecli.sqlexecute.sqlcipher_driver", return_value=driver), pytest.raises(RuntimeError) as error:
        SQLExecute(str(tmp_path / "test.db"), key=PASSWORD)
    candidate.close.assert_called_once()
    candidate.execute.assert_not_called()
    assert PASSWORD not in str(error.value) + caplog.text


def test_missing_cipher_version_closes_candidate(tmp_path):
    driver = Mock()
    candidate = driver.connect.return_value
    candidate.execute.return_value.fetchone.return_value = None
    with patch("litecli.sqlexecute.sqlcipher_driver", return_value=driver), pytest.raises(RuntimeError, match="requires SQLCipher"):
        SQLExecute(str(tmp_path / "test.db"), key=PASSWORD)
    candidate.set_key.assert_called_once_with(PASSWORD)
    candidate.execute.assert_called_once_with("PRAGMA cipher_version")
    candidate.close.assert_called_once()


def test_create_reopen_transactions_and_read_only(tmp_path, cipher):
    path = tmp_path / "test db"
    path.touch()
    db = SQLExecute(str(path), key=PASSWORD)
    assert db.driver is cipher
    assert db.conn is not None
    assert db.cipher_version and db.cipher_version.startswith("4.")
    assert PASSWORD not in repr(db)
    db.conn.close()
    assert path.stat().st_size > 0
    db.connect()
    assert list(db.tables()) == []
    list(db.run("CREATE TABLE users(name); INSERT INTO users VALUES ('Fabio');"))
    list(db.run("BEGIN; DELETE FROM users; ROLLBACK; BEGIN; UPDATE users SET name='Sam'; COMMIT;"))
    db.conn.close()
    plain = sqlite3.connect(path)
    with pytest.raises(sqlite3.DatabaseError):
        plain.execute("SELECT * FROM sqlite_master")
    plain.close()
    uri = path.as_uri() + "?mode=ro&cache=private"
    db = SQLExecute(uri, key=PASSWORD)
    db.connect()
    assert db.conn is not None
    assert db.database == uri
    assert db.conn.execute("SELECT * FROM users").fetchall() == [("Sam",)]
    with pytest.raises(cipher.OperationalError, match="readonly"):
        list(db.run("DELETE FROM users"))
    db.conn.close()


def test_read_only_missing_and_empty(tmp_path):
    path = tmp_path / "missing.db"
    uri = path.as_uri() + "?mode=ro"
    with pytest.raises(FileNotFoundError):
        SQLExecute(uri, key=PASSWORD)
    path.touch()
    with pytest.raises(ValueError, match="empty read-only"):
        SQLExecute(uri, key=PASSWORD)
    assert path.stat().st_size == 0


def test_reject_plaintext(tmp_path, cipher):
    path = tmp_path / "plain.db"
    plain = sqlite3.connect(path)
    plain.execute("CREATE TABLE users(name)")
    plain.close()
    original = path.read_bytes()
    with pytest.raises(RuntimeError, match="Invalid password"):
        SQLExecute(str(path), key=PASSWORD)
    assert path.read_bytes() == original


def test_cli_batch(tmp_path, cipher, caplog, monkeypatch):
    monkeypatch.delenv("LITECLI_PASSWORD", raising=False)
    runner = CliRunner()
    path = str(tmp_path / "cli.db")
    result = runner.invoke(cli, ["--encrypted", path, "-e", "SELECT 42 AS answer"], input=f"{PASSWORD}\n{PASSWORD}\n")
    assert result.exit_code == 0, result.output
    assert result.stdout == "answer\n42\n"
    assert "Confirm database password" in result.stderr
    result = runner.invoke(cli, ["-E", path, "--csv", "-e", "SELECT 42 AS answer"], input=f"{PASSWORD}\n")
    assert result.exit_code == 0, result.output
    assert result.stdout == '"answer"\n"42"\n'
    assert "Confirm" not in result.stderr
    result = runner.invoke(cli, ["-E", path, "-e", "SELECT 1"], input=f"{PASSWORD}wrong\n")
    assert result.exit_code == 1
    assert not result.stdout
    assert "Invalid password" in result.stderr
    assert PASSWORD not in result.output + caplog.text


def test_refresh_and_switch(tmp_path, cipher):
    first, second = (str(tmp_path / name) for name in ("one.db", "two.db"))
    db = SQLExecute(first, key=PASSWORD)
    other = SQLExecute(second, key="second")
    assert db.conn is not None and other.conn is not None
    other.conn.execute("CREATE TABLE products(price)")
    other.conn.close()
    app = LiteCli(db)
    refresher = app.completion_refresher

    def wait():
        thread = refresher._completer_thread
        if thread:
            thread.join(10)
        assert not refresher.is_refreshing()

    def complete(text, position=None):
        return {item.text for item in app.get_completions(text, position or len(text))}

    db.conn.executescript("CREATE TABLE users(name); CREATE VIEW names AS SELECT name FROM users;")
    app.refresh_completions()
    wait()
    assert "users" in complete("select * from us")
    assert "names" in complete("select * from na")
    assert "name" in complete("select u. from users u", 9)
    assert "select" in complete("sel")
    db.conn.executescript("ALTER TABLE users ADD COLUMN email; DROP VIEW names;")
    list(db.run("rehash"))
    wait()
    assert "email" in complete("select * from users where em")
    assert "names" not in complete("select * from na")
    with patch("click.prompt", side_effect=AssertionError("Unexpected password prompt")):
        list(db.run(".open"))
        wait()
    original = db.conn
    with patch("click.prompt", return_value="wrong"), pytest.raises(RuntimeError, match="Invalid password"):
        list(db.run(f".open {second}"))
    assert db.conn is original
    db.connect()
    assert list(db.tables()) == [("users",)]

    started, resume = Event(), Event()

    def pause(completer, executor):
        assert executor.conn is not db.conn
        started.set()
        assert resume.wait(10)

    refresher.refreshers = {"pause": pause, **refresher.refreshers}
    app.refresh_completions()
    assert started.wait(10)
    with patch("click.prompt", return_value="second") as prompt:
        list(db.run(f".open {second}"))
        prompt.assert_called_once()
    resume.set()
    wait()
    assert "products" in complete("select * from pr")
    assert "users" not in complete("select * from us")
    db.connect()
    assert list(db.tables()) == [("products",)]
    db.conn.close()
