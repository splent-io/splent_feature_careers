"""Only the panel's accounts read the job applications.

The inbox only asked for a login, so any registered account could read
every application, download the applicants' CVs, mark them read and delete
them, and the sidebar offered the link to everyone. Staff and admins get
in, a plain account gets 403 and an anonymous visitor is sent to log in.
The public application form stays public. Another feature can decide for
these screens with an access policy, and the sidebar link follows it.
"""

import io
import os
import re

import pytest
from flask_login import login_user
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_framework.decorators.decorators import register_access_policy
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_auth.repositories import UserRepository
from splent_io.splent_feature_careers.models import CareersApplication
from splent_io.splent_feature_careers.services import CareersService

CV = b"%PDF-1.4\n% A CV only the panel should read\n%%EOF\n"


def _marked_read(application_id):
    return db.session.get(CareersApplication, application_id).read is True


def _deleted_with_its_cv(application_id):
    return db.session.get(CareersApplication, application_id) is None and (
        os.listdir(CareersService().cv_dir()) == []
    )


# Every admin route of the feature, what a panel account gets back and, for
# a POST, what it must have changed. The id in a rule is replaced with a
# real, unread application that carries a CV. test_every_route_is_classified
# keeps the list complete, so a new route cannot skip these checks.
ADMIN_ENDPOINTS = [
    ("GET", "/admin/careers", 200, None),
    ("GET", "/admin/careers/<int:application_id>/cv", 200, None),
    ("POST", "/admin/careers/<int:application_id>/read", 302, _marked_read),
    ("POST", "/admin/careers/<int:application_id>/delete", 302, _deleted_with_its_cv),
]

# Every other rule the feature serves, open to everyone: the application
# form and the feature's stylesheet.
PUBLIC_ENDPOINTS = [
    ("GET", "/careers"),
    ("POST", "/careers"),
    ("GET", "/careers/<subfolder>/<path:filename>"),
]


@pytest.fixture(autouse=True)
def _cv_storage(test_app, tmp_path, monkeypatch):
    """Keep the CVs these tests store out of the product's uploads."""
    monkeypatch.setitem(test_app.config, "PROTECTED_UPLOADS_DIR", str(tmp_path))


def _ids(endpoint):
    method, rule, *_ = endpoint
    return f"{method} {rule}"


def _account(test_client, email, role):
    with test_client.application.app_context():
        user = UserRepository().create(
            email=email, password="analytical", active=True, role=role
        )
        return user.id


def _sign_in_as(test_client, user_id):
    with test_client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def _sign_in(test_client, role):
    _sign_in_as(test_client, _account(test_client, f"{role}-careers@example.com", role))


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
    """Send the request against a fresh application and return it with its id."""
    application_id = _application(test_client)
    url = re.sub(r"<[^>]+>", str(application_id), rule)
    if method == "POST":
        return test_client.post(url), application_id
    return test_client.get(url), application_id


def _sidebar_link(test_client, user_id):
    from splent_io.splent_feature_careers.hooks import careers_admin_link

    with test_client.application.test_request_context():
        login_user(db.session.get(User, user_id))
        return careers_admin_link()


@pytest.fixture
def access_policy(monkeypatch):
    """register_access_policy on an empty registry, put back after the test.

    The policies other features registered at startup come back untouched.
    """
    from splent_framework.decorators import decorators

    monkeypatch.setattr(decorators, "_policies", {})
    return register_access_policy


def _untouched():
    """The application is still there, still unread, and so is its CV."""
    [application] = CareersApplication.query.all()
    assert application.read is False
    with open(CareersService().cv_path(application), "rb") as stored:
        assert stored.read() == CV


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_anonymous_is_sent_to_log_in(test_client, endpoint):
    method, rule, *_ = endpoint
    response, _application_id = _call(test_client, method, rule)
    assert response.status_code == 302
    assert "login" in response.headers["Location"]
    with test_client.application.app_context():
        _untouched()


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_a_plain_account_is_refused(test_client, endpoint):
    method, rule, *_ = endpoint
    _sign_in(test_client, "user")
    response, _application_id = _call(test_client, method, rule)
    assert response.status_code == 403
    assert CV not in response.data
    with test_client.application.app_context():
        _untouched()


@pytest.mark.parametrize("role", ["staff", "admin"])
@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_a_panel_account_gets_in(test_client, endpoint, role):
    method, rule, expected, changed = endpoint
    _sign_in(test_client, role)
    response, application_id = _call(test_client, method, rule)
    assert response.status_code == expected
    if expected == 302:
        assert "login" not in response.headers["Location"]
    if rule.endswith("/cv"):
        assert response.data == CV
    if changed is not None:
        with test_client.application.app_context():
            assert changed(application_id)


def test_the_application_form_stays_public(test_client):
    assert test_client.get("/careers").status_code == 200


def test_every_route_is_classified(test_app):
    """A new route of any kind fails here until it joins one of the two lists."""
    package = "splent_io.splent_feature_careers"
    served = set()
    for rule in test_app.url_map.iter_rules():
        module = getattr(test_app.view_functions[rule.endpoint], "__module__", "")
        if (
            rule.endpoint.startswith("careers.")
            or module == package
            or module.startswith(package + ".")
        ):
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                served.add((method, rule.rule))

    gated = {(method, rule) for method, rule, *_ in ADMIN_ENDPOINTS}
    public = set(PUBLIC_ENDPOINTS)
    assert all(rule.startswith("/admin") for _, rule in gated)
    assert not any(rule.startswith("/admin") for _, rule in public)
    assert sorted(served - gated - public) == [], "classify these routes"
    assert sorted((gated | public) - served) == [], "these routes are gone"


@pytest.mark.parametrize(
    "role, shown", [("user", False), ("staff", True), ("admin", True)]
)
def test_the_sidebar_link_is_only_for_the_panel(test_client, role, shown):
    user_id = _account(test_client, f"sidebar-{role}-careers@example.com", role)
    assert ("/admin/careers" in _sidebar_link(test_client, user_id)) is shown


def test_an_access_policy_decides_for_the_screens_and_the_link(
    test_client, access_policy
):
    recruiter_id = _account(test_client, "recruiter-careers@example.com", "user")
    staff_id = _account(test_client, "staff-kept-out-careers@example.com", "staff")

    def recruiters(user, endpoint, view_args):
        if user.id == recruiter_id:
            return True
        if user.id == staff_id:
            return False
        return None

    access_policy("careers.admin", recruiters)

    # A plain account the policy lets in opens the screen and sees the link.
    assert "/admin/careers" in _sidebar_link(test_client, recruiter_id)
    _sign_in_as(test_client, recruiter_id)
    assert test_client.get("/admin/careers").status_code == 200

    # A staff account the policy refuses gets 403 and no link.
    assert _sidebar_link(test_client, staff_id) == ""
    _sign_in_as(test_client, staff_id)
    assert test_client.get("/admin/careers").status_code == 403
