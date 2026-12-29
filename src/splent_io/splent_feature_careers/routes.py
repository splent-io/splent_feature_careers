from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_babel import gettext as _

from splent_io.splent_feature_careers import careers_bp
from splent_io.splent_feature_careers.signals import careers_created
from splent_framework.decorators.decorators import role_required
from splent_framework.guard import RATE_LIMITED, form_guard
from splent_framework.roles import PANEL_ROLES
from splent_framework.services.file_access import send_protected_file
from splent_framework.services.service_locator import service_proxy
from splent_framework.settings.settings_schema import get_config
from splent_framework.urls import external_url_for


careers_service = service_proxy("CareersService")


def _form():
    return render_template(
        "careers/index.html", intro=get_config("careers").get("intro")
    )


def _again(message, status):
    """The form as the visitor filled it, with what is wrong. The CV has to
    be chosen again: a browser never fills a file field."""
    flash(message, "danger")
    return _form(), status


# Applications one address may send an hour (CAREERS_MAX_PER_HOUR), and the
# veto of careers-submitting, the signal a captcha listens to.
careers_guard = form_guard(
    "careers", "splent_feature_careers", per_address=5, setting="CAREERS_MAX_PER_HOUR"
)


# =====================================================================
# PUBLIC, the application form
# =====================================================================
@careers_bp.route("/careers", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return _form()

    refused = careers_guard.check()
    if refused:
        if refused.reason == RATE_LIMITED:
            return _again(
                _("Too many applications from this address. Try again later."), 429
            )
        return _again(_("Spam check failed, please try again."), 400)

    first_name = (request.form.get("first_name") or "").strip()
    last_name = (request.form.get("last_name") or "").strip()
    email = (request.form.get("email") or "").strip()
    university = (request.form.get("university") or "").strip()
    degree = (request.form.get("degree") or "").strip()
    talent_pool = bool(request.form.get("talent_pool"))
    cv_file = request.files.get("cv")

    if not (first_name and last_name and email):
        return _again(_("First name, last name and email are required."), 400)

    try:
        application = careers_service.create_application(
            first_name=first_name,
            last_name=last_name,
            email=email,
            university=university,
            degree=degree,
            talent_pool=talent_pool,
            cv_file=cv_file,
        )
    except ValueError:
        return _again(_("The CV must be a PDF file of up to 5 MB."), 400)

    # Notify the configured recipient. The application is already saved, so
    # a mail failure must not lose it, so wrap in try/except and still flash
    # success. The CV travels as an admin link, never as an attachment, so
    # the mailbox never becomes a second copy of personal data.
    mail = service_proxy("MailService")
    recipient = get_config("careers").get("recipient") or ""
    if not recipient:
        try:
            recipient = mail.from_address()
        except Exception:
            recipient = None

    if recipient:
        lines = [
            f"Name: {application.full_name}",
            f"Email: {application.email}",
            f"University: {application.university or 'not provided'}",
            f"Degree: {application.degree or 'not provided'}",
            "Talent pool: " + ("yes" if application.talent_pool else "no"),
        ]
        if application.cv_filename:
            lines.append(
                "CV: "
                + external_url_for("careers.admin_cv", application_id=application.id)
            )
        else:
            lines.append("CV: not provided")
        try:
            mail.send(
                to=recipient,
                subject="[Careers] Application from " + application.full_name,
                body="\n".join(lines) + "\n",
                reply_to=application.email,
            )
        except Exception:
            pass

    careers_created.send(None, application=application)

    success = get_config("careers").get("success_message") or (
        "Thanks for applying, we will be in touch."
    )
    flash(success, "success")
    return redirect(url_for("careers.index"))


# =====================================================================
# ADMIN, applications inbox
# =====================================================================
@careers_bp.route("/admin/careers", methods=["GET"])
@role_required(*PANEL_ROLES)
def admin_index():
    page = careers_service.applications_page()
    return render_template(
        "careers/admin/list.html", applications=page.items, page=page
    )


@careers_bp.route("/admin/careers/<int:application_id>/cv", methods=["GET"])
@role_required(*PANEL_ROLES)
def admin_cv(application_id):
    application = careers_service.get_or_404(application_id)
    path = careers_service.cv_path(application)
    if not path:
        abort(404)
    # The framework's protected send: a 404 for a file that is gone or
    # outside careers' folder, no cache anywhere, and the front's nginx
    # doing the transfer where PROTECTED_FILES_ACCEL_PREFIX says so.
    return send_protected_file(
        path,
        careers_service.cv_dir(),
        mimetype="application/pdf",
        download_name=application.cv_original_name or f"cv-{application.id}.pdf",
    )


@careers_bp.route("/admin/careers/<int:application_id>/read", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_read(application_id):
    careers_service.mark_read(application_id)
    flash(_("Application marked as read."), "success")
    return redirect(url_for("careers.admin_index"))


@careers_bp.route("/admin/careers/<int:application_id>/delete", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_delete(application_id):
    careers_service.delete_application(application_id)
    flash(_("Application deleted."), "success")
    return redirect(url_for("careers.admin_index"))
