from django.urls import path

from .auth_views import CsrfView, LoginView, LogoutView, MeView
from .views import OverviewView

urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
]

api_urlpatterns = [
    path("overview/", OverviewView.as_view(), name="overview"),
]
