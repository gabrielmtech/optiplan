from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Senha-Forte-123"


def csrf_client() -> tuple[APIClient, str]:
    """Cliente que EXIGE CSRF (como um navegador) e já obteve o token pelo endpoint dedicado."""
    client = APIClient(enforce_csrf_checks=True)
    token = client.get("/api/auth/csrf/").json()["csrfToken"]
    return client, token


class AnonymousAccessTests(TestCase):
    def test_api_requires_authentication(self):
        client = APIClient()
        for url in ["/api/products/", "/api/equipment/", "/api/oee/", "/api/demand/", "/api/inventory/",
                    "/api/optimization-runs/", "/api/overview/", "/api/auth/me/", "/api/schema/"]:
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 401, url)

    def test_anonymous_cannot_execute_optimization(self):
        self.assertEqual(APIClient().post("/api/optimization-runs/1/execute/").status_code, 401)

    def test_csrf_endpoint_is_public_and_sets_cookie(self):
        response = APIClient().get("/api/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)


class LoginLogoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("ana", password=PASSWORD, first_name="Ana", email="ana@example.com")

    def test_login_without_csrf_token_is_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post("/api/auth/login/", {"username": "ana", "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_login_success_then_me_then_logout(self):
        client, token = csrf_client()
        response = client.post("/api/auth/login/", {"username": "ana", "password": PASSWORD},
                               format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["username"], "ana")
        self.assertNotIn("password", body)
        self.assertFalse(body["is_superuser"])
        self.assertEqual(client.get("/api/auth/me/").json()["username"], "ana")
        # sessão permite acessar a API
        self.assertEqual(client.get("/api/products/").status_code, 200)
        # logout exige CSRF (o token pode ter sido rotacionado no login)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=token).status_code, 204)
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)

    def test_wrong_password_and_unknown_user_get_same_generic_message(self):
        client, token = csrf_client()
        wrong = client.post("/api/auth/login/", {"username": "ana", "password": "errada"},
                            format="json", HTTP_X_CSRFTOKEN=token)
        unknown = client.post("/api/auth/login/", {"username": "ninguem", "password": "errada"},
                              format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(wrong.json(), unknown.json())

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        client, token = csrf_client()
        response = client.post("/api/auth/login/", {"username": "ana", "password": PASSWORD},
                               format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 400)

    def test_login_requires_both_fields(self):
        client, token = csrf_client()
        response = client.post("/api/auth/login/", {"username": "ana"}, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 400)

    @override_settings(LOGIN_THROTTLE_RATE="3/min")
    def test_login_attempts_are_rate_limited(self):
        client, token = csrf_client()
        codes = [client.post("/api/auth/login/", {"username": "ana", "password": "x"},
                             format="json", HTTP_X_CSRFTOKEN=token).status_code for _ in range(5)]
        self.assertEqual(codes[:3], [400, 400, 400])
        self.assertIn(429, codes[3:])


class CsrfOnWritesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("bia", password=PASSWORD)

    def _logged_client(self):
        client, token = csrf_client()
        client.post("/api/auth/login/", {"username": "bia", "password": PASSWORD}, format="json", HTTP_X_CSRFTOKEN=token)
        return client

    def test_write_with_session_but_without_csrf_is_rejected(self):
        client = self._logged_client()
        response = client.post("/api/products/", {"official_code": "X-1", "name": "Produto"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_write_with_session_and_csrf_works(self):
        client = self._logged_client()
        token = client.cookies["csrftoken"].value
        response = client.post("/api/products/", {"official_code": "X-1", "name": "Produto"},
                               format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201)


class AdminAndHtmlViewsTests(TestCase):
    """O Admin e as telas HTML existentes continuam funcionando; as telas HTML agora exigem login."""

    def setUp(self):
        self.superuser = User.objects.create_superuser("root", "root@example.com", PASSWORD)
        self.regular = User.objects.create_user("carlos", password=PASSWORD)

    def test_admin_login_page_is_available(self):
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)

    def test_admin_works_for_superuser(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/planning/product/").status_code, 200)

    def test_html_views_redirect_anonymous_to_login(self):
        for url in ["/", "/rotas/", "/fluxo-industrial/", "/oee/", "/capacidade/"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response["Location"].startswith("/login/?next="))

    def test_html_views_work_for_non_staff_user(self):
        self.client.force_login(self.regular)
        for url in ["/", "/rotas/", "/fluxo-industrial/", "/oee/", "/capacidade/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_html_login_page_and_login_flow(self):
        self.assertEqual(self.client.get("/login/").status_code, 200)
        response = self.client.post("/login/", {"username": "carlos", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_html_logout_requires_post(self):
        self.client.force_login(self.regular)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 302)
