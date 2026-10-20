"""Only the panel's accounts read the job applications.

The inbox only asked for a login, so any registered account could read
every application, download the applicants' CVs, mark them read and delete
them, and the sidebar offered the link to everyone. Staff and admins get
in, a plain account gets 403 and an anonymous visitor is sent to log in.
The public application form stays public.
"""

import io
import re

import pytest
from flask_login import login_user
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_auth.repositories import UserRepository
from splent_io.splent_feature_careers.models import CareersApplication
from splent_io.splent_feature_careers.services import CareersService

# Every admin route of the feature and what a panel account gets back. The
# id in a rule is replaced with a real, unread application that carries a
# CV. test_every_admin_route_is_listed keeps the list complete, so a new
# route cannot skip these checks.
ADMIN_ENDPOINTS = [
    ("GET", "/admin/careers", 200),
    ("GET", "/admin/careers/<int:application_id>/cv", 200),
    ("POST", "/admin/careers/<int:application_id>/read", 302),
    ("POST", "/admin/careers/<int:application_id>/delete", 302),
]

CV = b"%PDF-1.4\n% A CV only the panel should read\n%%EOF\n"


@pytest.fixture(autouse=True)
def _cv_storage(test_app, tmp_path, monkeypatch):
    """Keep the CVs these tests store out of the product's uploads."""
    monkeypatch.setitem(test_app.config, "PROTECTED_UPLOADS_DIR", str(tmp_path))


def _ids(endpoint):
    method, rule, _ = endpoint
    return f"{method} {rule}"


def _account(test_client, email, role):
    with test_client.application.app_context():
        user = UserRepository().create(
            email=email, password="analytical", active=True, role=role
        )
        return user.id


def _sign_in(test_client, role):
    user_id = _account(test_client, f"{role}-careers@example.com", role)
    with test_client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def _application(test_client):
    with test_client.application.app_context():
        application = CareersService().create_application(
            first_name="Ada",
            last_name="Applicant",
            email="ada@example.com",
            cv_file=FileStorage(stream=io.BytesIO(CV), filename="ada.pdf"),
        )
        return application.id


def _call(test_client, method, rule):
    url = re.sub(r"<[^>]+>", str(_application(test_client)), rule)
    if method == "POST":
        return test_client.post(url)
    return test_client.get(url)


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_anonymous_is_sent_to_log_in(test_client, endpoint):
    method, rule, _ = endpoint
    response = _call(test_client, method, rule)
    assert response.status_code == 302
    assert "login" in response.headers["Location"]


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_a_plain_account_is_refused(test_client, endpoint):
    method, rule, _ = endpoint
    _sign_in(test_client, "user")
    response = _call(test_client, method, rule)
    assert response.status_code == 403
    assert CV not in response.data
    with test_client.application.app_context():
        # The application is still there, still unread, and so is its CV.
        [application] = CareersApplication.query.all()
        assert application.read is False
        with open(CareersService().cv_path(application), "rb") as stored:
            assert stored.read() == CV


@pytest.mark.parametrize("role", ["staff", "admin"])
@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_a_panel_account_gets_in(test_client, endpoint, role):
    method, rule, expected = endpoint
    _sign_in(test_client, role)
    response = _call(test_client, method, rule)
    assert response.status_code == expected
    if expected == 302:
        assert "login" not in response.headers["Location"]
    if rule.endswith("/cv"):
        assert response.data == CV


def test_the_application_form_stays_public(test_client):
    assert test_client.get("/careers").status_code == 200


def test_every_admin_route_is_listed(test_app):
    served = {
        (method, rule.rule)
        for rule in test_app.url_map.iter_rules()
        if rule.endpoint.startswith("careers.") and rule.rule.startswith("/admin")
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    assert served == {(method, rule) for method, rule, _ in ADMIN_ENDPOINTS}


@pytest.mark.parametrize(
    "role, shown", [("user", False), ("staff", True), ("admin", True)]
)
def test_the_sidebar_link_is_only_for_the_panel(test_client, role, shown):
    from splent_io.splent_feature_careers.hooks import careers_admin_link

    user_id = _account(test_client, f"sidebar-{role}-careers@example.com", role)
    with test_client.application.test_request_context():
        login_user(db.session.get(User, user_id))
        assert ("/admin/careers" in careers_admin_link()) is shown
