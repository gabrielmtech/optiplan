from rest_framework.routers import DefaultRouter
from .api_views import (ProductViewSet, EquipmentViewSet, ProductRouteViewSet, EquipmentFlowViewSet,
    PlannedDowntimeViewSet, OEERecordViewSet, PlanningScenarioViewSet, ProductDemandViewSet,
    InventoryItemViewSet, PurchaseOrderViewSet, EquipmentSetupViewSet, CapacityOverrideViewSet,
    OptimizationRunViewSet)
router = DefaultRouter()
router.register("products", ProductViewSet)
router.register("equipment", EquipmentViewSet)
router.register("routes", ProductRouteViewSet)
router.register("flows", EquipmentFlowViewSet)
router.register("downtimes", PlannedDowntimeViewSet)
router.register("oee", OEERecordViewSet)
router.register("scenarios", PlanningScenarioViewSet)
router.register("demand", ProductDemandViewSet)
router.register("inventory", InventoryItemViewSet)
router.register("purchases", PurchaseOrderViewSet)
router.register("setups", EquipmentSetupViewSet)
router.register("capacity-overrides", CapacityOverrideViewSet)
router.register("optimization-runs", OptimizationRunViewSet)
urlpatterns = router.urls
