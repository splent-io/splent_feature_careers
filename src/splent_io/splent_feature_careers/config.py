"""
careers feature configuration.

Reads this feature's environment variables into Flask app.config, which is
what the settings panel starts from. Every variable read here belongs under
[tool.splent.config] in pyproject.toml as well, with the same default, and
is shadowed by an admin-editable field of the same name (register_settings
in __init__.py), so the panel can change it at runtime.
"""

import os


def inject_config(app):
    app.config.update(
        {
            # Where application notifications are sent. Empty falls back to
            # the mail From address.
            "CAREERS_RECIPIENT": os.getenv("CAREERS_RECIPIENT", "").strip(),
            # Paragraph shown above the public application form.
            "CAREERS_INTRO": os.getenv("CAREERS_INTRO", "").strip(),
            # Flash shown after a successful application.
            "CAREERS_SUCCESS_MESSAGE": os.getenv("CAREERS_SUCCESS_MESSAGE", "").strip(),
        }
    )
