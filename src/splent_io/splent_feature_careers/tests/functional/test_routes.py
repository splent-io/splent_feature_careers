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


def test_a_refused_form_comes_back_as_it_was_filled(test_client, monkeypatch):
    """A captcha that failed answered with an empty form."""
    from splent_framework.guard import NOT_VERIFIED, Refused

    from splent_io.splent_feature_careers import routes

    monkeypatch.setattr(
        routes.careers_guard, "check", lambda *args, **kw: Refused(NOT_VERIFIED)
    )
    response = test_client.post(
        "/careers",
        data={
            "first_name": "Ana",
            "last_name": "Ruiz",
            "email": "ana@example.com",
            "university": "Sevilla",
            "degree": "Software",
            "talent_pool": "1",
        },
    )

    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "alert-danger" in page
    for value in ("Ana", "Ruiz", "ana@example.com", "Sevilla", "Software"):
        assert f'value="{value}"' in page
    assert "checked" in page


def test_a_form_nobody_has_sent_is_empty(test_client):
    page = test_client.get("/careers").get_data(as_text=True)
    assert 'name="email"' in page
    assert "None" not in page.split("<form", 1)[1].split("</form>")[0]
