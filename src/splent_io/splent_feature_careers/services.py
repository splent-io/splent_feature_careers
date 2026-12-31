import os
import uuid

from splent_framework.storage import feature_storage

from splent_io.splent_feature_careers.repositories import CareersRepository
from splent_framework.services.BaseService import BaseService
from splent_framework.services.service_locator import service_proxy
from splent_framework.settings.settings_schema import get_config
from splent_framework.urls import external_url_for

# A CV is a small document; anything bigger than this is not a resume.
MAX_CV_BYTES = 5 * 1024 * 1024


def is_pdf(filename, stream) -> bool:
    """True when the upload looks like a real PDF (name and magic bytes).

    Reads the first bytes and rewinds, so the stream stays usable.
    """
    if not filename or not filename.lower().endswith(".pdf"):
        return False
    head = stream.read(5)
    stream.seek(0)
    return head == b"%PDF-"


class CareersService(BaseService):
    def __init__(self):
        super().__init__(CareersRepository())

    # ── queries ──────────────────────────────────────────────────────────
    def all_applications(self):
        """Every application, newest first."""
        return self.repository.all_newest_first()

    def applications_newest_first(self):
        """The query of every application, for a screen to page."""
        return self.repository.newest_first()

    def pending_count(self) -> int:
        """How many applications are still unread (for the sidebar badge)."""
        return self.repository.count_pending()

    def talent_pool(self):
        """Applicants who consented to stay on the candidate list."""
        return self.repository.talent_pool()

    # ── CV storage ───────────────────────────────────────────────────────
    def cv_dir(self) -> str:
        """Where CVs live: careers' private folder of the storage
        (splent_framework.storage), which nothing serves; only the admin
        download route sends them."""
        return feature_storage(__name__).private_dir

    def store_cv(self, file_storage) -> str:
        """Persist an uploaded CV and return the stored filename.

        Raises ValueError when the upload is not a PDF or is too large. The
        stored name is generated, never the applicant's, so an upload can't
        traverse paths or clobber another candidate's file.
        """
        if not is_pdf(file_storage.filename, file_storage.stream):
            raise ValueError("cv-not-pdf")
        file_storage.stream.seek(0, os.SEEK_END)
        size = file_storage.stream.tell()
        file_storage.stream.seek(0)
        if size > MAX_CV_BYTES:
            raise ValueError("cv-too-large")
        directory = self.cv_dir()
        os.makedirs(directory, exist_ok=True)
        stored = f"{uuid.uuid4().hex}.pdf"
        file_storage.save(os.path.join(directory, stored))
        return stored

    def cv_path(self, application) -> str | None:
        """Absolute path to an application's stored CV, or None."""
        if application is None or not application.cv_filename:
            return None
        return os.path.join(self.cv_dir(), application.cv_filename)

    # ── mutations ────────────────────────────────────────────────────────
    def create_application(
        self,
        first_name,
        last_name,
        email,
        university="",
        degree="",
        talent_pool=False,
        cv_file=None,
    ):
        """Persist a submitted application (storing its CV first) and return it."""
        cv_filename = None
        cv_original_name = None
        if cv_file is not None and getattr(cv_file, "filename", ""):
            cv_filename = self.store_cv(cv_file)
            cv_original_name = cv_file.filename
        return self.repository.create(
            first_name=first_name,
            last_name=last_name,
            email=email,
            university=university or "",
            degree=degree or "",
            talent_pool=bool(talent_pool),
            cv_filename=cv_filename,
            cv_original_name=cv_original_name,
            read=False,
        )

    def notify(self, application):
        """Mail an application to the configured recipient, or to the address
        the site sends from. It is already saved, so a mail that fails must
        not lose it. The CV travels as an admin link, never as an attachment,
        so the mailbox never becomes a second copy of personal data."""
        mail = service_proxy("MailService")
        recipient = get_config("careers").get("recipient") or ""
        if not recipient:
            try:
                recipient = mail.from_address()
            except Exception:
                recipient = None
        if not recipient:
            return
        cv = "not provided"
        if application.cv_filename:
            cv = external_url_for("careers.admin_cv", application_id=application.id)
        lines = [
            f"Name: {application.full_name}",
            f"Email: {application.email}",
            f"University: {application.university or 'not provided'}",
            f"Degree: {application.degree or 'not provided'}",
            "Talent pool: " + ("yes" if application.talent_pool else "no"),
            f"CV: {cv}",
        ]
        try:
            mail.send(
                to=recipient,
                subject="[Careers] Application from " + application.full_name,
                body="\n".join(lines) + "\n",
                reply_to=application.email,
            )
        except Exception:
            pass

    def mark_read(self, application_id):
        """Flag an application as read."""
        return self.repository.update(application_id, read=True)

    def delete_application(self, application_id):
        """Remove an application and its stored CV file."""
        application = self.repository.get_by_id(application_id)
        if application is None:
            return None
        path = self.cv_path(application)
        result = self.repository.delete(application_id)
        # The row is gone; a leftover file is only disk noise, never data
        # loss, so a failed unlink must not undo the delete.
        if path:
            try:
                os.remove(path)
            except OSError:
                pass
        return result
