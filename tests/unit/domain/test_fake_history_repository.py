"""The history repository contract, run against the in-memory fake."""

import pytest

from tests.contracts.history_repository import (
    RetentionContract,
    SaveAndReadContract,
    SearchContract,
)


@pytest.fixture
def repository(in_memory_history_repository):
    """A fresh in-memory fake for each contract test."""
    return in_memory_history_repository


class TestSaveAndRead(SaveAndReadContract):
    pass


class TestSearch(SearchContract):
    pass


class TestRetention(RetentionContract):
    pass
