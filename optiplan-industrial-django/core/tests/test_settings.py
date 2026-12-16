import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def import_settings(**env):
    """Importa config.settings num processo isolado com variáveis controladas."""
    clean = {k: v for k, v in os.environ.items() if k not in {"DEBUG", "SECRET_KEY", "POSTGRES_HOST", "USE_HTTPS"}}
    clean.update(env)
    code = "import config.settings as s; print(s.DEBUG, s.SECRET_KEY == 'unsafe-development-key')"
    return subprocess.run([sys.executable, "-c", code], cwd=BASE_DIR, env=clean, capture_output=True, text=True)


class SecretKeySettingsTests(SimpleTestCase):
    def test_placeholder_key_is_rejected_outside_debug(self):
        result = import_settings(DEBUG="0", SECRET_KEY="change-me-in-production")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr)

    def test_missing_key_is_rejected_outside_debug(self):
        result = import_settings(DEBUG="0", SECRET_KEY="")
        self.assertNotEqual(result.returncode, 0)

    def test_real_key_is_accepted_outside_debug(self):
        result = import_settings(DEBUG="0", SECRET_KEY="uma-chave-longa-e-aleatoria-1234567890-abcdef")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("False False", result.stdout)

    def test_debug_keeps_development_fallback(self):
        result = import_settings(DEBUG="1", SECRET_KEY="change-me-in-production")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("True True", result.stdout)


class CsrfTrustedOriginsTests(SimpleTestCase):
    """Regressão do 403 do React: variável vazia não pode anular o padrão de desenvolvimento."""

    def origins(self, **env):
        clean = {k: v for k, v in os.environ.items() if k not in {"DEBUG", "SECRET_KEY", "CSRF_TRUSTED_ORIGINS", "POSTGRES_HOST"}}
        clean.update(env)
        code = "import config.settings as s; print(','.join(s.CSRF_TRUSTED_ORIGINS))"
        r = subprocess.run([sys.executable, "-c", code], cwd=BASE_DIR, env=clean, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_variavel_vazia_em_debug_usa_o_padrao_do_vite(self):
        self.assertEqual(self.origins(DEBUG="1", CSRF_TRUSTED_ORIGINS=""), "http://localhost:5173,http://127.0.0.1:5173")

    def test_variavel_ausente_em_debug_usa_o_padrao_do_vite(self):
        self.assertIn("http://localhost:5173", self.origins(DEBUG="1"))

    def test_producao_com_variavel_vazia_nao_confia_em_localhost(self):
        self.assertEqual(self.origins(DEBUG="0", SECRET_KEY="uma-chave-longa-e-aleatoria-1234567890-abcdef", CSRF_TRUSTED_ORIGINS=""), "")

    def test_valor_explicito_e_respeitado(self):
        self.assertEqual(self.origins(DEBUG="0", SECRET_KEY="uma-chave-longa-e-aleatoria-1234567890-abcdef", CSRF_TRUSTED_ORIGINS="https://optiplan.exemplo.com"), "https://optiplan.exemplo.com")
