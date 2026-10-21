"""Only the panel's accounts read the job applications.

The inbox only asked for a login, so any registered account could read
every application, download the applicants' CVs, mark them read and delete
them, and the sidebar offered the link to everyone. Staff and admins get
in, a plain account gets 403 and an anonymous visitor is sent to log in,
while the application form and its styles open without an account.
Another feature can decide for these screens with an access policy, and the
sidebar link follows it.

Every test here runs without the access policies other features register at
startup, so the product's own policies cannot open or close these screens
behind the test's back. They come back when each test ends.
"""

import io
import os
import re

import pytest
from flask import Flask
from flask_login import login_user
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_framework.decorators.decorators import register_access_policy
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_auth.repositories import UserRepository
from splent_io.splent_feature_careers import careers_bp
from splent_io.splent_feature_careers.models import CareersApplication
from splent_io.splent_feature_careers.services import CareersService

pytestmark = pytest.mark.usefixtures("no_access_policies")

PACKAGE = "splent_io.splent_feature_careers"

# The start of every feature's package, a refiner's included.
FEATURE_PACKAGES = "splent_io.splent_feature_"

# A file the blueprint's assets route serves.
ASSET = {"subfolder": "css", "filename": "careers.css"}

CV = b"%PDF-1.4\n% A CV only the panel should read\n%%EOF\n"

# What a visitor sends through the public form, without a CV.
VISITOR_FORM = {
    "first_name": "Grace",
    "last_name": "Visitor",
    "email": "applied-without-an-account@example.com",
}


def _untouched():
    """The application is still there, still unread, and so is its CV."""
    [application] = CareersApplication.query.all()
    with open(CareersService().cv_path(application), "rb") as stored:
        return application.read is False and stored.read() == CV


def _marked_read(application_id):
    return db.session.get(CareersApplication, application_id).read is True


def _deleted_with_its_cv(application_id):
    return db.session.get(CareersApplication, application_id) is None and (
        os.listdir(CareersService().cv_dir()) == []
    )


def _stored_and_back_to_the_form(response):
    return response.headers["Location"].endswith("/careers") and [
        a.email for a in CareersApplication.query.all()
    ] == [VISITOR_FORM["email"]]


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

# Every other rule the feature serves, open to everyone, what a visitor
# without an account gets back and, for a POST, what it must have done. The
# assets route is the framework's and serves the form's styles to every
# visitor.
PUBLIC_ENDPOINTS = [
    ("GET", "/careers", 200, None),
    ("POST", "/careers", 302, _stored_and_back_to_the_form),
    ("GET", "/careers/<subfolder>/<path:filename>", 200, None),
]


class _NoMail:
    """A mail service that sends nothing, so no test waits on SMTP."""

    def from_address(self):
        return "hiring@example.com"

    def send(self, **kwargs):
        return True


@pytest.fixture(autouse=True)
def _cv_storage(test_app, tmp_path, monkeypatch):
    """Keep the CVs these tests store out of the product's uploads."""
    monkeypatch.setitem(test_app.config, "PROTECTED_UPLOADS_DIR", str(tmp_path))


def _ids(endpoint):
    method, rule, *_ = endpoint
    return f"{method} {rule}"


def _in_package(module):
    return module == PACKAGE or module.startswith(PACKAGE + ".")


def _served(app):
    """(method, rule) for every rule this feature serves.

    A rule counts when its endpoint is on this feature's blueprint or its
    view lives in this feature's package. The endpoint brings in the assets
    route, whose view is the framework's BaseBlueprint, and the module
    brings in any rule the feature adds to the app outside the blueprint.
    A view from another feature's package is left out even on this
    blueprint. A refiner adds it through extends.routes, and its own suite
    classifies it.
    """
    served = set()
    for rule in app.url_map.iter_rules():
        module = getattr(app.view_functions[rule.endpoint], "__module__", "") or ""
        ours = rule.endpoint.startswith(careers_bp.name + ".") or _in_package(module)
        refined = module.startswith(FEATURE_PACKAGES) and not _in_package(module)
        if ours and not refined:
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                served.add((method, rule.rule))
    return served


def _address(rule, **values):
    """The rule with each <converter:name> replaced by values[name]."""
    return re.sub(
        r"<(?:[^:>]+:)?([^>]+)>", lambda match: str(values[match.group(1)]), rule
    )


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


def _public_call(test_client, method, rule):
    url = _address(rule, **ASSET)
    if method == "POST":
        return test_client.post(url, data=VISITOR_FORM)
    return test_client.get(url)


def _sidebar_link(test_client, user_id):
    from splent_io.splent_feature_careers.hooks import careers_admin_link

    with test_client.application.test_request_context():
        login_user(db.session.get(User, user_id))
        return careers_admin_link()


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_anonymous_is_sent_to_log_in(test_client, endpoint):
    method, rule, *_ = endpoint
    response, _application_id = _call(test_client, method, rule)
    assert response.status_code == 302
    assert "login" in response.headers["Location"]
    with test_client.application.app_context():
        assert _untouched()


@pytest.mark.parametrize("endpoint", ADMIN_ENDPOINTS, ids=_ids)
def test_a_plain_account_is_refused(test_client, endpoint):
    method, rule, *_ = endpoint
    _sign_in(test_client, "user")
    response, _application_id = _call(test_client, method, rule)
    assert response.status_code == 403
    assert CV not in response.data
    with test_client.application.app_context():
        assert _untouched()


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
    with test_client.application.app_context():
        if changed is None:
            # A GET only reads, the CV download included.
            assert _untouched()
        else:
            assert changed(application_id)


@pytest.mark.parametrize("endpoint", PUBLIC_ENDPOINTS, ids=_ids)
def test_a_public_route_opens_without_an_account(test_client, monkeypatch, endpoint):
    method, rule, expected, done = endpoint
    # A blank Turnstile secret keeps a captcha feature from vetoing a request
    # that carries no token, and a mail feature sends nothing. This test is
    # about who may send the form.
    app = test_client.application
    monkeypatch.setitem(app.config, "TURNSTILE_SECRET_KEY", "")
    services = getattr(app, "splent_services", {})
    if "MailService" in services:
        monkeypatch.setitem(services, "MailService", _NoMail)
    response = _public_call(test_client, method, rule)
    assert response.status_code == expected
    if expected == 302:
        assert "login" not in response.headers["Location"]
    if done is not None:
        with app.app_context():
            assert done(response)


def test_every_route_is_classified(test_app):
    """A new route of any kind fails here until it joins one of the two lists."""
    served = _served(test_app)
    gated = {(method, rule) for method, rule, *_ in ADMIN_ENDPOINTS}
    public = {(method, rule) for method, rule, *_ in PUBLIC_ENDPOINTS}
    assert all(rule.startswith("/admin") for _, rule in gated)
    assert not any(rule.startswith("/admin") for _, rule in public)
    assert sorted(served - gated - public) == [], "classify these routes"
    assert sorted((gated | public) - served) == [], "these routes are gone"


@pytest.mark.usefixtures("test_app")
def test_a_view_a_refiner_adds_is_left_to_its_own_suite():
    """A view from another feature's package on this blueprint is left out.

    The refiner's package starts as this one does, as a refiner's often
    does, so only this package and its modules count as the feature's own.
    The feature's views and the assets route stay in.
    """
    app = Flask(__name__)
    app.register_blueprint(careers_bp)

    def refined():
        return ""

    refined.__module__ = PACKAGE + "_refined.routes"
    app.add_url_rule("/admin/careers/refined", f"{careers_bp.name}.refined", refined)
    served = _served(app)
    assert ("GET", "/admin/careers/refined") not in served
    assert ("GET", "/admin/careers") in served
    assert ("GET", "/careers/<subfolder>/<path:filename>") in served


@pytest.mark.parametrize(
    "role, shown", [("user", False), ("staff", True), ("admin", True)]
)
def test_the_sidebar_link_is_only_for_the_panel(test_client, role, shown):
    user_id = _account(test_client, f"sidebar-{role}-careers@example.com", role)
    assert ("/admin/careers" in _sidebar_link(test_client, user_id)) is shown


def test_an_access_policy_decides_for_the_screens_and_the_link(
    test_client, no_access_policies
):
    recruiter_id = _account(test_client, "recruiter-careers@example.com", "user")
    staff_id = _account(test_client, "staff-kept-out-careers@example.com", "staff")

    def recruiters(user, endpoint, view_args):
        if user.id == recruiter_id:
            return True
        if user.id == staff_id:
            return False
        return None

    # Registered inside no_access_policies, so it goes when the test ends and
    # the policies other features registered at startup come back.
    register_access_policy("careers.admin", recruiters)

    # A plain account the policy lets in sees the link and opens the screen.
    assert "/admin/careers" in _sidebar_link(test_client, recruiter_id)
    _sign_in_as(test_client, recruiter_id)
    assert test_client.get("/admin/careers").status_code == 200

    # A staff account the policy refuses gets no link, and 403.
    assert _sidebar_link(test_client, staff_id) == ""
    _sign_in_as(test_client, staff_id)
    assert test_client.get("/admin/careers").status_code == 403
