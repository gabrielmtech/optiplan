from rest_framework import serializers
from core.serializers import CleanedModelSerializer
from .models import (Product, Equipment, EquipmentAlias, ProductRoute, RouteStep, RouteStepEquipment,
    ScenarioEquipment, ScenarioRouteSelection, EquipmentFlow, PlannedDowntime,
    OEERecord, PlanningScenario, ImportBatch, ImportIssue, ProductDemand, InventoryItem,
    PurchaseOrder, EquipmentSetup, CapacityOverride, OptimizationRun, OptimizationAllocation)

class ProductSerializer(CleanedModelSerializer):
    class Meta: model = Product; fields = "__all__"
class EquipmentSerializer(CleanedModelSerializer):
    class Meta: model = Equipment; fields = "__all__"
class EquipmentAliasSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    class Meta: model = EquipmentAlias; fields = "__all__"
class RouteStepEquipmentSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    equipment_tag = serializers.CharField(source="equipment.tag", read_only=True)
    class Meta: model = RouteStepEquipment; fields = "__all__"
class RouteStepSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True, allow_null=True, default="")
    eligible_equipments = RouteStepEquipmentSerializer(many=True, read_only=True)
    class Meta: model = RouteStep; fields = "__all__"
class ProductRouteSerializer(CleanedModelSerializer):
    steps = RouteStepSerializer(many=True, read_only=True)
    product_code = serializers.CharField(source="product.official_code", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta: model = ProductRoute; fields = "__all__"
class ScenarioEquipmentSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    equipment_tag = serializers.CharField(source="equipment.tag", read_only=True)
    class Meta: model = ScenarioEquipment; fields = "__all__"
class ScenarioRouteSelectionSerializer(CleanedModelSerializer):
    route_name = serializers.CharField(source="route.name", read_only=True)
    route_kind = serializers.CharField(source="route.route_kind", read_only=True)
    product_code = serializers.CharField(source="route.product.official_code", read_only=True)
    class Meta: model = ScenarioRouteSelection; fields = "__all__"
class ImportIssueSerializer(CleanedModelSerializer):
    class Meta: model = ImportIssue; fields = "__all__"
class ImportBatchSerializer(CleanedModelSerializer):
    issues_count = serializers.IntegerField(source="issues.count", read_only=True)
    class Meta: model = ImportBatch; fields = "__all__"
class EquipmentFlowSerializer(CleanedModelSerializer):
    class Meta: model = EquipmentFlow; fields = "__all__"
class PlannedDowntimeSerializer(CleanedModelSerializer):
    class Meta: model = PlannedDowntime; fields = "__all__"
class OEERecordSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, allow_null=True, default=None)
    is_current = serializers.BooleanField(read_only=True)
    class Meta: model = OEERecord; fields = "__all__"
class PlanningScenarioSerializer(CleanedModelSerializer):
    class Meta: model = PlanningScenario; fields = "__all__"
class ProductDemandSerializer(CleanedModelSerializer):
    product_code = serializers.CharField(source="product.official_code", read_only=True)
    class Meta: model = ProductDemand; fields = "__all__"
class InventoryItemSerializer(CleanedModelSerializer):
    class Meta: model = InventoryItem; fields = "__all__"
class PurchaseOrderSerializer(CleanedModelSerializer):
    class Meta: model = PurchaseOrder; fields = "__all__"
class EquipmentSetupSerializer(CleanedModelSerializer):
    class Meta: model = EquipmentSetup; fields = "__all__"
class CapacityOverrideSerializer(CleanedModelSerializer):
    class Meta: model = CapacityOverride; fields = "__all__"
class OptimizationAllocationSerializer(CleanedModelSerializer):
    product_code = serializers.CharField(source="product.official_code", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    class Meta: model = OptimizationAllocation; fields = "__all__"
class OptimizationRunSerializer(CleanedModelSerializer):
    allocations = OptimizationAllocationSerializer(many=True, read_only=True)
    class Meta: model = OptimizationRun; fields = "__all__"
