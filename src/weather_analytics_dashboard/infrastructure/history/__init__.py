"""History storage infrastructure for Weather Analytics Dashboard."""

from .sqlite_history_repository import SqliteHistoryRepository

__all__ = [
    "SqliteHistoryRepository",
]
