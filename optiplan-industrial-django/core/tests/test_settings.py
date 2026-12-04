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
