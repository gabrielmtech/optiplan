from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import (Product, Equipment, ProductRoute, EquipmentFlow, PlannedDowntime, OEERecord,
    PlanningScenario, ProductDemand, InventoryItem, PurchaseOrder, EquipmentSetup, CapacityOverride,
    OptimizationRun)
from .serializers import (ProductSerializer, EquipmentSerializer, ProductRouteSerializer,
    EquipmentFlowSerializer, PlannedDowntimeSerializer, OEERecordSerializer, PlanningScenarioSerializer,
    ProductDemandSerializer, InventoryItemSerializer, PurchaseOrderSerializer, EquipmentSetupSerializer,
    CapacityOverrideSerializer, OptimizationRunSerializer)
from .services.optimizer import execute_run

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    search_fields = ["official_code", "name", "family"]
    filterset_fields = ["family", "active"]
class EquipmentViewSet(viewsets.ModelViewSet):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer
    search_fields = ["name", "sector", "stage"]
    filterset_fields = ["sector", "active"]
class ProductRouteViewSet(viewsets.ModelViewSet):
    queryset = ProductRoute.objects.select_related("product").prefetch_related("steps__equipment").order_by("id")
    serializer_class = ProductRouteSerializer
class EquipmentFlowViewSet(viewsets.ModelViewSet):
    queryset = EquipmentFlow.objects.select_related("upstream", "downstream", "product").order_by("id")
    serializer_class = EquipmentFlowSerializer
class PlannedDowntimeViewSet(viewsets.ModelViewSet):
    queryset = PlannedDowntime.objects.prefetch_related("equipment", "lines")
    serializer_class = PlannedDowntimeSerializer
class OEERecordViewSet(viewsets.ModelViewSet):
    queryset = OEERecord.objects.select_related("equipment", "imported_batch")
    serializer_class = OEERecordSerializer
    filterset_fields = ["equipment", "source", "period", "shift"]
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
class OptimizationRunViewSet(viewsets.ModelViewSet):
    queryset = OptimizationRun.objects.select_related("scenario").prefetch_related("allocations")
    serializer_class = OptimizationRunSerializer
    filterset_fields = ["scenario", "engine", "status"]
    @action(detail=True, methods=["post"])
    def execute(self, request, pk=None):
        run = self.get_object()
        run = execute_run(run)
        return Response(self.get_serializer(run).data,
                        status=status.HTTP_200_OK if run.status != "failed" else status.HTTP_422_UNPROCESSABLE_ENTITY)
