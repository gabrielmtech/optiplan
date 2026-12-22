from rest_framework.routers import DefaultRouter
from .api_views import (ProductViewSet, EquipmentViewSet, EquipmentAliasViewSet, ProductRouteViewSet,
    ScenarioEquipmentViewSet, ScenarioRouteSelectionViewSet, EquipmentFlowViewSet,
    PlannedDowntimeViewSet, OEERecordViewSet, ImportBatchViewSet, ImportIssueViewSet,
    PlanningScenarioViewSet, ProductDemandViewSet, InventoryItemViewSet, PurchaseOrderViewSet,
    EquipmentSetupViewSet, CapacityOverrideViewSet, OptimizationRunViewSet)
router = DefaultRouter()
router.register("products", ProductViewSet)
router.register("equipment", EquipmentViewSet)
router.register("equipment-aliases", EquipmentAliasViewSet)
router.register("routes", ProductRouteViewSet)
router.register("scenario-equipments", ScenarioEquipmentViewSet)
router.register("scenario-routes", ScenarioRouteSelectionViewSet)
router.register("imports", ImportBatchViewSet)
router.register("import-issues", ImportIssueViewSet)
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
