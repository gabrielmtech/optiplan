from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core import urls as core_urls
from planning import views

urlpatterns = [
    path("admin/", admin.site.urls),
    # Autenticação para telas HTML (usuários que não são "staff" não conseguem entrar pelo login do Admin).
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    # API
    path("api/auth/", include("core.urls")),
    path("api/", include(core_urls.api_urlpatterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/", include("planning.api_urls")),
    # Telas HTML existentes (agora exigem login)
    path("rotas/", views.route_explorer, name="route_explorer"),
    path("fluxo-industrial/", views.flow_map, name="flow_map"),
    path("oee/", views.oee_dashboard, name="oee_dashboard"),
    path("capacidade/", views.capacity_dashboard, name="capacity_dashboard"),
    path("", views.home, name="home"),
]
