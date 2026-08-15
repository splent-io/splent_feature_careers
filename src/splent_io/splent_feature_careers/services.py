import os
import uuid

from flask import current_app

from splent_io.splent_feature_careers.models import CareersApplication
from splent_io.splent_feature_careers.repositories import CareersRepository
from splent_framework.services.BaseService import BaseService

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

    def pending_count(self) -> int:
        """How many applications are still unread (for the sidebar badge)."""
        return CareersApplication.query.filter_by(read=False).count()

    def talent_pool(self):
        """Applicants who consented to stay on the candidate list."""
        return self.repository.talent_pool()

    # ── CV storage ───────────────────────────────────────────────────────
    def cv_dir(self) -> str:
        """Where CVs live. Outside static/ so the web server never exposes
        them; only the admin download route can send them. Shares the
        product's protected uploads volume when one is configured (media
        mounts it in production), falling back to the instance path.
        """
        base = current_app.config.get("PROTECTED_UPLOADS_DIR") or os.path.join(
            current_app.instance_path, "protected_uploads"
        )
        return os.path.join(base, "careers")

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
