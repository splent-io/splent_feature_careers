"""
Functional tests for splent_feature_careers.

Functional tests use Flask's test client to exercise full HTTP
request/response cycles (GET, POST, redirects, rendered HTML).
"""


def test_index_is_reachable(test_client):
    """The public application form exists (200 if public, 302 if login required)."""
    response = test_client.get("/careers")
    assert response.status_code in (200, 302)


def test_admin_inbox_requires_login(test_client):
    response = test_client.get("/admin/careers", follow_redirects=False)
    assert response.status_code in (302, 401)


def test_admin_cv_download_requires_login(test_client):
    response = test_client.get("/admin/careers/1/cv", follow_redirects=False)
    assert response.status_code in (302, 401)
