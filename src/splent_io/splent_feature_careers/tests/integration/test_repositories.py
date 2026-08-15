"""
Integration tests for splent_feature_careers.

The repository's queries run against the real test database, without going
through HTTP.
"""

from datetime import datetime

from splent_io.splent_feature_careers.repositories import CareersRepository


def _seed(repo):
    older = repo.create(
        first_name="Ana",
        last_name="Diaz",
        email="ana@example.com",
        talent_pool=True,
        read=True,
        created_at=datetime(2026, 1, 1, 10, 0),
    )
    newer = repo.create(
        first_name="Ben",
        last_name="Ruiz",
        email="ben@example.com",
        talent_pool=False,
        read=False,
        created_at=datetime(2026, 2, 1, 10, 0),
    )
    return older, newer


def test_all_newest_first_orders_by_date(test_client):
    with test_client.application.app_context():
        repo = CareersRepository()
        older, newer = _seed(repo)
        assert [a.id for a in repo.all_newest_first()] == [newer.id, older.id]


def test_pending_only_returns_unread(test_client):
    with test_client.application.app_context():
        repo = CareersRepository()
        older, newer = _seed(repo)
        assert [a.id for a in repo.pending()] == [newer.id]


def test_talent_pool_only_returns_consenting(test_client):
    with test_client.application.app_context():
        repo = CareersRepository()
        older, newer = _seed(repo)
        assert [a.id for a in repo.talent_pool()] == [older.id]
