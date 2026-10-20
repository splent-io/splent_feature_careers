import os

from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from splent_io.splent_feature_careers import careers_bp
from splent_io.splent_feature_careers.signals import (
    careers_created,
    careers_submitting,
)
from splent_framework.decorators.decorators import role_required
from splent_framework.services.service_locator import service_proxy
from splent_framework.settings.settings_schema import get_config

# Only the panel's accounts read applications and CVs (as in the admin dashboard).
PANEL_ROLES = ("admin", "staff")

careers_service = service_proxy("CareersService")


# =====================================================================
# PUBLIC — the application form
# =====================================================================
@careers_bp.route("/careers", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template(
            "careers/index.html", intro=get_config("careers").get("intro")
        )

    # Let any listener (a captcha provider, a spam filter…) veto the
    # submission. careers knows nothing about captchas — they connect to
    # this signal.
    results = careers_submitting.send(
        None, form=request.form, remoteip=request.remote_addr
    )
    if any(value is False for _, value in results):
        flash("Spam check failed, please try again.", "danger")
        return redirect(url_for("careers.index"))

    first_name = (request.form.get("first_name") or "").strip()
    last_name = (request.form.get("last_name") or "").strip()
    email = (request.form.get("email") or "").strip()
    university = (request.form.get("university") or "").strip()
    degree = (request.form.get("degree") or "").strip()
    talent_pool = bool(request.form.get("talent_pool"))
    cv_file = request.files.get("cv")

    if not (first_name and last_name and email):
        flash("First name, last name and email are required.", "danger")
        return redirect(url_for("careers.index"))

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
        flash("The CV must be a PDF file of up to 5 MB.", "danger")
        return redirect(url_for("careers.index"))

    # Notify the configured recipient. The application is already saved, so
    # a mail failure must not lose it — wrap in try/except and still flash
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
                + url_for(
                    "careers.admin_cv",
                    application_id=application.id,
                    _external=True,
                )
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
# ADMIN — applications inbox
# =====================================================================
@careers_bp.route("/admin/careers", methods=["GET"])
@role_required(*PANEL_ROLES)
def admin_index():
    return render_template(
        "careers/admin/list.html",
        applications=careers_service.all_applications(),
    )


@careers_bp.route("/admin/careers/<int:application_id>/cv", methods=["GET"])
@role_required(*PANEL_ROLES)
def admin_cv(application_id):
    application = careers_service.get_or_404(application_id)
    path = careers_service.cv_path(application)
    if not path or not os.path.isfile(path):
        abort(404)
    return send_file(
        path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=application.cv_original_name or f"cv-{application.id}.pdf",
    )


@careers_bp.route("/admin/careers/<int:application_id>/read", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_read(application_id):
    careers_service.mark_read(application_id)
    flash("Application marked as read.", "success")
    return redirect(url_for("careers.admin_index"))


@careers_bp.route("/admin/careers/<int:application_id>/delete", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_delete(application_id):
    careers_service.delete_application(application_id)
    flash("Application deleted.", "success")
    return redirect(url_for("careers.admin_index"))
