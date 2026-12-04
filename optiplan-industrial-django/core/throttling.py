from django.conf import settings
from rest_framework.throttling import AnonRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    """Limita tentativas de login por IP. A taxa vem de ``settings.LOGIN_THROTTLE_RATE`` (lida a cada requisição)."""

    scope = "login"

    def get_rate(self):
        return getattr(settings, "LOGIN_THROTTLE_RATE", "10/min")
