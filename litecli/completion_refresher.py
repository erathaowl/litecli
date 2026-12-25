from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Callable

from .packages.special.main import COMMANDS
from .sqlcompleter import SQLCompleter
from .sqlexecute import SQLExecute


class CompletionRefresher(object):
    refreshers: dict[str, Callable] = OrderedDict()

    def __init__(self) -> None:
        self._completer_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._pending: tuple[SQLExecute, Callable | list[Callable], dict] | None = None

    def refresh(
        self,
        executor: SQLExecute,
        callbacks: Callable | list[Callable],
        completer_options: dict | None = None,
    ) -> list[tuple]:
        """Creates a SQLCompleter object and populates it with the relevant
        completion suggestions in a background thread.

        executor - SQLExecute object, used to extract the credentials to connect
                   to the database.
        callbacks - A function or a list of functions to call after the thread
                    has completed the refresh. The newly created completion
                    object will be passed in as an argument to each callback.
        completer_options - dict of options to pass to SQLCompleter.

        """
        if completer_options is None:
            completer_options = {}

        with self._lock:
            if executor.dbname == ":memory:":
                # Only the owning thread can inspect this connection.
                self._completer_thread = None
                self._pending = None
                completer = self._populate(executor, completer_options)
                for callback in [callbacks] if callable(callbacks) else callbacks:
                    callback(completer)
            elif self.is_refreshing():
                self._pending = (executor, callbacks, completer_options)
                return [(None, None, None, "Auto-completion refresh restarted.")]
            else:
                self._completer_thread = threading.Thread(
                    target=self._bg_refresh,
                    args=(executor, callbacks, completer_options),
                    name="completion_refresh",
                    daemon=True,
                )
                self._completer_thread.start()
        return [(None, None, None, "Auto-completion refresh started in the background.")]

    def is_refreshing(self) -> bool:
        return bool(self._completer_thread and self._completer_thread.is_alive())

    def _bg_refresh(
        self,
        sqlexecute: SQLExecute,
        callbacks: Callable | list[Callable],
        completer_options: dict,
    ) -> None:
        while True:
            connection = sqlexecute.conn
            executor = None
            try:
                executor = sqlexecute.clone()
                completer = self._populate(executor, completer_options)
            except (sqlexecute.driver.Error, RuntimeError, OSError, ValueError) as exc:
                sqlexecute.logger.warning("Completion refresh failed: %s", exc)
                completer = None
            finally:
                if executor is not None and executor.conn is not None:
                    executor.conn.close()
            with self._lock:
                if self._completer_thread is not threading.current_thread():
                    return
                if self._pending is not None:
                    sqlexecute, callbacks, completer_options = self._pending
                    self._pending = None
                    continue
                if completer is not None and connection is sqlexecute.conn:
                    for callback in [callbacks] if callable(callbacks) else callbacks:
                        callback(completer)
                self._completer_thread = None
                return

    def _populate(self, executor: SQLExecute, options: dict) -> SQLCompleter:
        completer = SQLCompleter(private=executor.private, **options)
        for refresh in self.refreshers.values():
            refresh(completer, executor)
        return completer


def refresher(name: str, refreshers: dict[str, Callable] = CompletionRefresher.refreshers) -> Callable:
    """Decorator to add the decorated function to the dictionary of
    refreshers. Any function decorated with a @refresher will be executed as
    part of the completion refresh routine."""

    def wrapper(wrapped: Callable) -> Callable:
        refreshers[name] = wrapped
        return wrapped

    return wrapper


@refresher("databases")
def refresh_databases(completer: SQLCompleter, executor: SQLExecute) -> None:
    completer.extend_database_names(executor.databases())


@refresher("schemata")
def refresh_schemata(completer: SQLCompleter, executor: SQLExecute) -> None:
    # name of the current database.
    completer.extend_schemata(executor.dbname)
    completer.set_dbname(executor.dbname)


@refresher("tables")
def refresh_tables(completer: SQLCompleter, executor: SQLExecute) -> None:
    table_cols = list(executor.table_columns())
    completer.extend_relations(table_cols, kind="tables")
    completer.extend_columns(table_cols, kind="tables")


@refresher("functions")
def refresh_functions(completer: SQLCompleter, executor: SQLExecute) -> None:
    completer.extend_functions(executor.functions())


@refresher("special_commands")
def refresh_special(completer: SQLCompleter, executor: SQLExecute) -> None:
    completer.extend_special_commands(list(COMMANDS.keys()))
