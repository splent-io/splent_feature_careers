"""Signals emitted by the careers feature.

careers stays decoupled from anti-spam: it emits ``careers-submitting`` and
any listener (a captcha provider, a spam filter…) may return False to veto
the submission, mirroring contact's ``contact-submitting``.
``careers-created`` fires after an application is stored, for things like
notifications or counters.
"""

from splent_framework.signals.signal_utils import define_signal

careers_submitting = define_signal("careers-submitting", "splent_feature_careers")
careers_created = define_signal("careers-created", "splent_feature_careers")
