from django.contrib import admin
from .models import (Product, Equipment, ProductRoute, RouteStep, EquipmentFlow, ProductionLine,
                     PlannedDowntime, EquipmentShift, Holiday, ImportBatch, OEERecord, PlanningScenario, ProductDemand, InventoryItem, PurchaseOrder, EquipmentSetup, CapacityOverride, OptimizationRun, OptimizationAllocation)

class RouteStepInline(admin.TabularInline):
    model = RouteStep
    extra = 0
    autocomplete_fields = ("equipment",)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("official_code", "name", "family", "active")
    search_fields = ("official_code", "name", "family")
    list_filter = ("family", "active")

@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "sector", "stage", "active")
    search_fields = ("name", "sector", "stage")
    list_filter = ("sector", "active")

@admin.register(ProductRoute)
class ProductRouteAdmin(admin.ModelAdmin):
    list_display = ("product", "name", "source", "active")
    search_fields = ("product__official_code", "product__name")
    inlines = [RouteStepInline]

@admin.register(EquipmentFlow)
class EquipmentFlowAdmin(admin.ModelAdmin):
    list_display = ("upstream", "downstream", "product", "dependency_type", "active")
    list_filter = ("dependency_type", "active")
    autocomplete_fields = ("upstream", "downstream", "product")

@admin.register(OEERecord)
class OEERecordAdmin(admin.ModelAdmin):
    list_display = ("equipment", "value", "source", "period", "shift", "reference_date")
    list_filter = ("source", "period", "shift")
    search_fields = ("equipment__name", "period", "shift")
    autocomplete_fields = ("equipment",)
    date_hierarchy = "reference_date"

@admin.register(PlanningScenario)
class PlanningScenarioAdmin(admin.ModelAdmin):
    list_display = ("name", "oee_reference", "period", "active")
    list_filter = ("oee_reference", "active")

@admin.register(ProductionLine)
class ProductionLineAdmin(admin.ModelAdmin):
    filter_horizontal = ("equipment",)

@admin.register(PlannedDowntime)
class PlannedDowntimeAdmin(admin.ModelAdmin):
    list_display = ("title", "scope", "start_at", "end_at", "interpretation_status")
    filter_horizontal = ("equipment", "lines")
    list_filter = ("scope", "interpretation_status")

admin.site.register(EquipmentShift)
admin.site.register(Holiday)
admin.site.register(ImportBatch)


@admin.register(ProductDemand)
class ProductDemandAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity", "period_start", "period_end", "priority")
    list_filter = ("period_start", "priority")
    search_fields = ("product__official_code", "product__name")

@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "product", "quantity", "unit", "as_of")
    list_filter = ("kind", "as_of")
    search_fields = ("name", "code", "product__official_code")

@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("code", "item_name", "quantity", "expected_date", "status")
    list_filter = ("status", "expected_date")
    search_fields = ("code", "item_code", "item_name", "supplier")

@admin.register(EquipmentSetup)
class EquipmentSetupAdmin(admin.ModelAdmin):
    list_display = ("equipment", "from_product", "to_product", "duration_minutes")
    list_filter = ("equipment",)

@admin.register(CapacityOverride)
class CapacityOverrideAdmin(admin.ModelAdmin):
    list_display = ("equipment", "period_start", "period_end", "available_hours")
    list_filter = ("equipment",)

class OptimizationAllocationInline(admin.TabularInline):
    model = OptimizationAllocation
    extra = 0
    readonly_fields = ("product", "route_step", "equipment", "planned_quantity", "required_hours", "sequence")

@admin.register(OptimizationRun)
class OptimizationRunAdmin(admin.ModelAdmin):
    list_display = ("id", "scenario", "engine", "status", "period_start", "period_end", "created_at")
    list_filter = ("engine", "status", "scenario")
    inlines = [OptimizationAllocationInline]
