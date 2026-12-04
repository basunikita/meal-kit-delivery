"""Talks to MySQL. Runs only SQL handed to it; it holds none of its own."""

import time
from dataclasses import dataclass
from typing import Mapping, Protocol

import mysql.connector
from mysql.connector import errorcode


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    user: str
    password: str
    database: str

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "DbSettings":
        return cls(
            host=env.get("DB_HOST", "127.0.0.1"),
            port=int(env.get("DB_PORT", "3306")),
            user=env.get("DB_USER", "root"),
            password=env.get("DB_PASSWORD", ""),
            database=env.get("DB_NAME", "mealkit"),
        )

    def describe(self) -> str:
        return f"{self.database} on {self.host}:{self.port}"


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    elapsed_ms: float


@dataclass(frozen=True)
class ConnectionStatus:
    ok: bool
    message: str


class DatabaseError(Exception):
    pass


class Database(Protocol):
    def status(self) -> ConnectionStatus: ...

    def select(self, sql: str, params: dict[str, object], limit: int) -> QueryResult: ...

    def insert(self, sql: str, params: dict[str, object]) -> int: ...


def friendly_error(err: mysql.connector.Error, settings: DbSettings) -> str:
    if err.errno in (errorcode.CR_CONN_HOST_ERROR, errorcode.CR_UNKNOWN_HOST):
        return (
            f"Can't reach MySQL at {settings.host}:{settings.port}. "
            "Is the MySQL server running?"
        )
    if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
        return "MySQL rejected the user name or password in .env."
    if err.errno == errorcode.ER_BAD_DB_ERROR:
        return (
            f"Database '{settings.database}' doesn't exist yet. "
            "Create it, or fix DB_NAME in .env."
        )
    return f"MySQL error {err.errno}: {err.msg}"


def fill_in_error(err: Exception) -> str:
    """The connector raises these when it can't fill the SQL's placeholders."""
    return f"The inputs couldn't be filled into the SQL ({err}). Write every input as %(name)s."


class MySqlDatabase:
    def __init__(self, settings: DbSettings):
        self.settings = settings

    def _connect(self):
        # consume_results lets us close after reading only the first rows
        # of a huge result without an "Unread result found" error.
        return mysql.connector.connect(
            host=self.settings.host,
            port=self.settings.port,
            user=self.settings.user,
            password=self.settings.password,
            database=self.settings.database,
            connection_timeout=5,
            consume_results=True,
        )

    def status(self) -> ConnectionStatus:
        try:
            connection = self._connect()
        except mysql.connector.Error as err:
            return ConnectionStatus(False, friendly_error(err, self.settings))
        connection.close()
        return ConnectionStatus(True, f"Connected to {self.settings.describe()}")

    def select(self, sql: str, params: dict[str, object], limit: int) -> QueryResult:
        try:
            connection = self._connect()
            try:
                cursor = connection.cursor()
                started = time.perf_counter()
                cursor.execute(sql, params)
                if cursor.description is None:
                    columns, rows = [], []
                else:
                    columns = [column[0] for column in cursor.description]
                    rows = cursor.fetchmany(limit + 1)
                elapsed_ms = (time.perf_counter() - started) * 1000
            finally:
                connection.close()
        except mysql.connector.Error as err:
            raise DatabaseError(friendly_error(err, self.settings)) from err
        except (KeyError, ValueError, TypeError) as err:
            raise DatabaseError(fill_in_error(err)) from err
        return QueryResult(columns, rows[:limit], len(rows) > limit, elapsed_ms)

    def insert(self, sql: str, params: dict[str, object]) -> int:
        try:
            connection = self._connect()
            try:
                cursor = connection.cursor()
                cursor.execute(sql, params)
                connection.commit()
                return cursor.rowcount
            except mysql.connector.Error:
                connection.rollback()
                raise
            finally:
                connection.close()
        except mysql.connector.Error as err:
            raise DatabaseError(friendly_error(err, self.settings)) from err
        except (KeyError, ValueError, TypeError) as err:
            raise DatabaseError(fill_in_error(err)) from err
