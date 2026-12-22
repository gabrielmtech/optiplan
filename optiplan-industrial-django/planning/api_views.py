import os
import tempfile
import uuid
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from .models import (Product, Equipment, EquipmentAlias, ProductRoute, ScenarioEquipment,
    ScenarioRouteSelection, EquipmentFlow, PlannedDowntime, OEERecord, ImportBatch, ImportIssue,
    PlanningScenario, ProductDemand, InventoryItem, PurchaseOrder, EquipmentSetup, CapacityOverride,
    OptimizationRun)
from .serializers import (ProductSerializer, EquipmentSerializer, EquipmentAliasSerializer,
    ProductRouteSerializer, ScenarioEquipmentSerializer, ScenarioRouteSelectionSerializer,
    EquipmentFlowSerializer, PlannedDowntimeSerializer, OEERecordSerializer, ImportBatchSerializer,
    ImportIssueSerializer, PlanningScenarioSerializer, ProductDemandSerializer,
    InventoryItemSerializer, PurchaseOrderSerializer, EquipmentSetupSerializer,
    CapacityOverrideSerializer, OptimizationRunSerializer)
from .services.importing.reader import normalize
from .services.importing.importer_b2 import import_v10_workbook, preview_v10_workbook
from .services.optimizer import execute_run

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    search_fields = ["official_code", "name", "family"]
    filterset_fields = ["family", "active"]
class EquipmentViewSet(viewsets.ModelViewSet):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer
    search_fields = ["name", "tag", "sector", "stage"]
    filterset_fields = ["sector", "active"]
class EquipmentAliasViewSet(viewsets.ModelViewSet):
    queryset = EquipmentAlias.objects.select_related("equipment", "confirmed_by").all()
    serializer_class = EquipmentAliasSerializer
    filterset_fields = ["equipment", "source"]
class ProductRouteViewSet(viewsets.ModelViewSet):
    queryset = ProductRoute.objects.select_related("product").prefetch_related(
        "steps__equipment", "steps__eligible_equipments__equipment"
    ).order_by("id")
    serializer_class = ProductRouteSerializer
    search_fields = ["product__official_code", "product__name", "name", "route_index"]
    filterset_fields = ["product", "route_kind", "is_operational_eligible", "active"]
class ScenarioEquipmentViewSet(viewsets.ModelViewSet):
    queryset = ScenarioEquipment.objects.select_related("scenario", "equipment").all()
    serializer_class = ScenarioEquipmentSerializer
    filterset_fields = ["scenario", "equipment", "selected"]
class ScenarioRouteSelectionViewSet(viewsets.ModelViewSet):
    queryset = ScenarioRouteSelection.objects.select_related("scenario", "route", "route__product").all()
    serializer_class = ScenarioRouteSelectionSerializer
    filterset_fields = ["scenario", "route", "selected"]
class EquipmentFlowViewSet(viewsets.ModelViewSet):
    queryset = EquipmentFlow.objects.select_related("upstream", "downstream", "product").order_by("id")
    serializer_class = EquipmentFlowSerializer
class PlannedDowntimeViewSet(viewsets.ModelViewSet):
    queryset = PlannedDowntime.objects.prefetch_related("equipment", "lines")
    serializer_class = PlannedDowntimeSerializer
class OEERecordViewSet(viewsets.ModelViewSet):
    queryset = OEERecord.objects.select_related("equipment", "imported_batch", "created_by", "supersedes", "superseded_by")
    serializer_class = OEERecordSerializer
    filterset_fields = ["equipment", "source", "period", "shift", "validation_status"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("current") == "true":
            qs = qs.filter(superseded_by__isnull=True)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user if self.request.user.is_authenticated else None)
class PlanningScenarioViewSet(viewsets.ModelViewSet):
    queryset = PlanningScenario.objects.all()
    serializer_class = PlanningScenarioSerializer
class ProductDemandViewSet(viewsets.ModelViewSet):
    queryset = ProductDemand.objects.select_related("product")
    serializer_class = ProductDemandSerializer
    filterset_fields = ["product", "priority"]
class InventoryItemViewSet(viewsets.ModelViewSet):
    queryset = InventoryItem.objects.select_related("product")
    serializer_class = InventoryItemSerializer
    filterset_fields = ["kind", "product"]
class PurchaseOrderViewSet(viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.all()
    serializer_class = PurchaseOrderSerializer
    filterset_fields = ["status", "expected_date"]
class EquipmentSetupViewSet(viewsets.ModelViewSet):
    queryset = EquipmentSetup.objects.select_related("equipment", "from_product", "to_product").order_by("id")
    serializer_class = EquipmentSetupSerializer
    filterset_fields = ["equipment", "to_product"]
class CapacityOverrideViewSet(viewsets.ModelViewSet):
    queryset = CapacityOverride.objects.select_related("equipment")
    serializer_class = CapacityOverrideSerializer
    filterset_fields = ["equipment"]
class ImportBatchViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportBatch.objects.all().order_by("-created_at")
    serializer_class = ImportBatchSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @action(detail=False, methods=["post"])
    def preview(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "Arquivo obrigatório (campo 'file')."}, status=status.HTTP_400_BAD_REQUEST)
        stage_dir = os.path.join(tempfile.gettempdir(), "optiplan_v10_uploads")
        os.makedirs(stage_dir, exist_ok=True)
        upload_id = f"{uuid.uuid4().hex}_{os.path.basename(upload.name)}"
        staged_path = os.path.join(stage_dir, upload_id)
        with open(staged_path, "wb+") as dst:
            for chunk in upload.chunks():
                dst.write(chunk)
        result = preview_v10_workbook(staged_path)
        result["upload_id"] = upload_id
        result["filename"] = upload.name
        return Response(result, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"])
    def confirm(self, request):
        upload_id = request.data.get("upload_id", "")
        filename = request.data.get("filename")
        scenario_id = request.data.get("scenario_id")
        if not upload_id or "/" in upload_id or "\\" in upload_id:
            return Response({"detail": "upload_id inválido."}, status=status.HTTP_400_BAD_REQUEST)
        staged_path = os.path.join(tempfile.gettempdir(), "optiplan_v10_uploads", upload_id)
        if not os.path.exists(staged_path):
            return Response({"detail": "Arquivo de pré-análise não encontrado ou expirado."}, status=status.HTTP_404_NOT_FOUND)
        scenario = PlanningScenario.objects.filter(pk=scenario_id).first() if scenario_id else None
        batch = import_v10_workbook(staged_path, user=request.user, scenario=scenario, filename=filename)
        try:
            os.remove(staged_path)
        except OSError:
            pass
        return Response(self.get_serializer(batch).data, status=status.HTTP_201_CREATED)


class ImportIssueViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportIssue.objects.select_related("batch", "resolved_by").all()
    serializer_class = ImportIssueSerializer
    filterset_fields = ["batch", "severity", "code", "resolution_status"]

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        issue = self.get_object()
        equipment_id = request.data.get("equipment_id")
        new_status = request.data.get("resolution_status", ImportIssue.ResolutionStatus.RESOLVED)
        if equipment_id and issue.raw_identifier:
            eq = Equipment.objects.filter(pk=equipment_id).first()
            if not eq:
                return Response({"detail": "Equipamento não encontrado."}, status=status.HTTP_404_NOT_FOUND)
            EquipmentAlias.objects.update_or_create(
                normalized_name=normalize(issue.raw_identifier),
                defaults={
                    "equipment": eq,
                    "raw_name": issue.raw_identifier,
                    "source": "issue_resolution",
                    "confirmed_by": request.user if request.user.is_authenticated else None,
                    "confirmed_at": timezone.now(),
                },
            )
        issue.resolution_status = new_status
        issue.resolved_by = request.user if request.user.is_authenticated else None
        issue.resolved_at = timezone.now()
        issue.save(update_fields=["resolution_status", "resolved_by", "resolved_at", "updated_at"])
        return Response(self.get_serializer(issue).data, status=status.HTTP_200_OK)


class OptimizationRunViewSet(viewsets.ModelViewSet):
    queryset = OptimizationRun.objects.select_related("scenario").prefetch_related("allocations")
    serializer_class = OptimizationRunSerializer
    filterset_fields = ["scenario", "engine", "status"]
    @action(detail=True, methods=["post"])
    def execute(self, request, pk=None):
        run = self.get_object()
        mode = request.data.get("mode")
        objective = request.data.get("objective")
        solver = request.data.get("solver")
        run = execute_run(run, mode=mode, objective=objective, solver=solver)
        return Response(self.get_serializer(run).data,
                        status=status.HTTP_200_OK if run.status != "failed" else status.HTTP_422_UNPROCESSABLE_ENTITY)
