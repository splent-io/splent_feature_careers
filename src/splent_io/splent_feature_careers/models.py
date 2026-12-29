from splent_framework.dates import utcnow
from splent_framework.db import db


class CareersApplication(db.Model):
    """A job application submitted through the public careers form.

    Stored even when the notification email fails to send, so nothing is
    lost. ``talent_pool`` records the applicant's consent to stay on the
    official candidate list for future openings. ``read`` flags whether an
    admin has triaged it.
    """

    __tablename__ = "careers_application"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(255), nullable=False)
    last_name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    university = db.Column(db.String(255), default="")
    degree = db.Column(db.String(255), default="")
    # The CV is optional. ``cv_filename`` is the generated name inside the
    # protected uploads storage; ``cv_original_name`` is what the applicant
    # called the file, kept only to name the admin download.
    cv_filename = db.Column(db.String(255), nullable=True)
    cv_original_name = db.Column(db.String(255), nullable=True)
    talent_pool = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    read = db.Column(db.Boolean, default=False, index=True)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __repr__(self):
        return f"CareersApplication<{self.id} from {self.email}>"
