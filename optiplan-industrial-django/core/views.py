from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import OverviewSerializer
from .services.overview import build_overview


class OverviewView(APIView):
    """Indicadores reais da visão geral (somente leitura, exige autenticação)."""

    @extend_schema(responses=OverviewSerializer)
    def get(self, request):
        return Response(build_overview())
