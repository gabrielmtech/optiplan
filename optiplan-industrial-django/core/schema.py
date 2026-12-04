from drf_spectacular.extensions import OpenApiAuthenticationExtension


class ApiSessionAuthenticationScheme(OpenApiAuthenticationExtension):
    """Descreve a autenticação por sessão (cookie) no OpenAPI."""

    target_class = "core.authentication.ApiSessionAuthentication"
    name = "sessionAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "cookie", "name": "sessionid",
                "description": "Sessão do Django. Requisições de escrita exigem o cabeçalho X-CSRFToken."}
