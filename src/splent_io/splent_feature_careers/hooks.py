"""Template hooks for splent_feature_careers.

Adds an admin "Careers" link to the authenticated sidebar, with a badge
showing how many applications are still unread. The public "Careers" nav
entry is declared via register_nav_item() in __init__.py, not here.
"""

from flask import request, url_for

from splent_framework.decorators.decorators import has_role
from splent_framework.hooks.template_hooks import register_template_hook
from splent_framework.services.service_locator import service_proxy
from splent_io.splent_feature_careers.routes import PANEL_ROLES


def careers_admin_link():
    """Sidebar entry for the applications inbox, with the unread count.

    Drawn for the accounts the screen lets in. Asking with the endpoint the
    link opens makes it follow an access policy another feature registers.
    """
    if not has_role(*PANEL_ROLES, endpoint="careers.admin_index"):
        return ""
    active = (
        "active"
        if request.endpoint and request.endpoint.startswith("careers.admin")
        else ""
    )
    pending = 0
    try:
        pending = service_proxy("CareersService").pending_count()
    except Exception:
        pass
    badge = f' <span class="badge bg-danger">{pending}</span>' if pending else ""
    return (
        f'<li class="sidebar-item {active}">'
        f'<a class="sidebar-link" href="{url_for("careers.admin_index")}">'
        '<i class="align-middle" data-feather="briefcase"></i> '
        f'<span class="align-middle">Careers</span>{badge}</a></li>'
    )


register_template_hook("layout.authenticated_sidebar", careers_admin_link)
