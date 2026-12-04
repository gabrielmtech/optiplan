from rest_framework.authentication import SessionAuthentication


class ApiSessionAuthentication(SessionAuthentication):
    """Autenticação por sessão do Django com CSRF, devolvendo 401 (e não 403) a quem não está autenticado.

    O cabeçalho ``WWW-Authenticate`` faz o DRF responder 401, o que permite ao frontend distinguir
    "sessão ausente/expirada" de "sem permissão".
    """

    def authenticate_header(self, request):
        return "Session"
