from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import CsrfResponseSerializer
from .throttling import LoginRateThrottle


class UserSerializer(serializers.Serializer):
    """Dados mínimos do usuário autenticado. Não expõe hash de senha, e-mail de terceiros nem permissões internas."""

    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.CharField()
    is_staff = serializers.BooleanField()
    is_superuser = serializers.BooleanField()
    groups = serializers.SerializerMethodField()

    def get_groups(self, user) -> list[str]:
        return list(user.groups.values_list("name", flat=True))


class LoginInputSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False, write_only=True)


class CsrfView(APIView):
    """Define o cookie CSRF para o frontend. Deve ser chamado antes do primeiro POST."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=CsrfResponseSerializer)
    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"detail": "Cookie CSRF definido.", "csrfToken": get_token(request)})


class LoginView(APIView):
    """Login por sessão. O CSRF é exigido mesmo sem sessão prévia, e há limite de tentativas por IP."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginRateThrottle]

    @method_decorator(csrf_protect)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    @extend_schema(request=LoginInputSerializer, responses={200: UserSerializer, 400: None, 429: None})
    def post(self, request):
        data = LoginInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = authenticate(request, username=data.validated_data["username"], password=data.validated_data["password"])
        if user is None or not user.is_active:
            return Response({"detail": "Usuário ou senha inválidos."}, status=status.HTTP_400_BAD_REQUEST)
        login(request, user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)
