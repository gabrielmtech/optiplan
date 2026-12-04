from rest_framework import serializers
from core.serializers import CleanedModelSerializer
from .models import (Product, Equipment, ProductRoute, RouteStep, EquipmentFlow, PlannedDowntime,
    OEERecord, PlanningScenario, ProductDemand, InventoryItem, PurchaseOrder, EquipmentSetup,
    CapacityOverride, OptimizationRun, OptimizationAllocation)

class ProductSerializer(CleanedModelSerializer):
    class Meta: model = Product; fields = "__all__"
class EquipmentSerializer(CleanedModelSerializer):
    class Meta: model = Equipment; fields = "__all__"
class RouteStepSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    class Meta: model = RouteStep; fields = "__all__"
class ProductRouteSerializer(CleanedModelSerializer):
    steps = RouteStepSerializer(many=True, read_only=True)
    product_code = serializers.CharField(source="product.official_code", read_only=True)
    class Meta: model = ProductRoute; fields = "__all__"
class EquipmentFlowSerializer(CleanedModelSerializer):
    class Meta: model = EquipmentFlow; fields = "__all__"
class PlannedDowntimeSerializer(CleanedModelSerializer):
    class Meta: model = PlannedDowntime; fields = "__all__"
class OEERecordSerializer(CleanedModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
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
