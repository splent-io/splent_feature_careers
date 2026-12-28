import os

from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.nav.nav_registry import register_nav_item
from splent_framework.services.service_locator import register_service
from splent_framework.utils.path_utils import protected_uploads_dir

from splent_io.splent_feature_careers.services import CareersService

careers_bp = create_blueprint(__name__)


def init_feature(app):
    from splent_framework.assets.asset_registry import register_asset
    from splent_framework.settings.settings_schema import register_settings
    from splent_framework.storage import register_storage_move

    # The CVs careers kept in the product's shared protected uploads go to
    # its private folder of the storage at start (splent storage:migrate).
    # Asked for then, not now: media puts PROTECTED_UPLOADS_DIR in the
    # config, and it may load after careers.
    register_storage_move(
        "careers", lambda app: os.path.join(protected_uploads_dir(), "careers")
    )

    register_service(app, "CareersService", CareersService)

    # Public application-form styles, shipped through the asset registry
    # (never inline / CDN) from the feature's OWN assets/css/careers.css.
    register_asset(
        "css", "careers.assets", order=100, subfolder="css", filename="careers.css"
    )

    # Public main-nav entry; surfaces only when the feature is selected.
    register_nav_item(key="careers", label="Careers", href="/careers", order=50)

    # Declarative admin settings. The framework renders the panel and
    # persists the values; routes read them via get_config("careers"). Each
    # field shadows the CAREERS_* variable of the same name declared in
    # [tool.splent.config], so a deployment can preset it and the panel can
    # change it afterwards.
    register_settings(
        "careers",
        "Careers",
        [
            {
                "key": "recipient",
                "type": "text",
                "default": "",
                "label": "Recipient email",
                "help": "Where application notifications are sent. Empty uses the mail From address.",
            },
            {
                "key": "intro",
                "type": "text",
                "default": "If you are interested in working with us, fill in this form.",
                "label": "Intro text",
                "help": "Shown above the public application form.",
            },
            {
                "key": "success_message",
                "type": "text",
                "default": "Thanks for applying, we will be in touch.",
                "label": "Success message",
            },
        ],
        icon="briefcase",
    )


def inject_context_vars(app):
    return {}
