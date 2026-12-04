"""Indicadores da visão geral calculados exclusivamente a partir dos dados existentes no banco.

Somente leitura. Nenhum valor é estimado ou fictício: o que não pode ser calculado com os dados atuais
(por exemplo, meta × realizado, que depende de modelos ainda inexistentes) não aparece aqui.
"""
from django.db.models import Count

from planning.models import (
    Equipment, InventoryItem, OEERecord, OptimizationRun, PlanningScenario, Product, ProductDemand,
    ProductRoute, PurchaseOrder, RouteStep,
)

NO_FAMILY_LABEL = "(sem família)"


def build_overview() -> dict:
    products_by_family = [
        {"family": row["family"] or NO_FAMILY_LABEL, "count": row["total"]}
        for row in (
            Product.objects.filter(active=True)
            .values("family")
            .annotate(total=Count("id"))
            .order_by("-total", "family")
        )
    ]
    runs_by_status = {
        row["status"]: row["total"]
        for row in OptimizationRun.objects.values("status").annotate(total=Count("id"))
    }
    oee_by_source = {
        row["source"]: row["total"]
        for row in OEERecord.objects.values("source").annotate(total=Count("id"))
    }
    return {
        "counts": {
            "products_active": Product.objects.filter(active=True).count(),
            "equipment_active": Equipment.objects.filter(active=True).count(),
            "routes_active": ProductRoute.objects.filter(active=True).count(),
            "route_steps": RouteStep.objects.count(),
            "oee_records": OEERecord.objects.count(),
            "scenarios": PlanningScenario.objects.count(),
            "demands": ProductDemand.objects.count(),
            "inventory_items": InventoryItem.objects.count(),
            "purchase_orders": PurchaseOrder.objects.count(),
            "optimization_runs": OptimizationRun.objects.count(),
        },
        "products_by_family": products_by_family,
        "runs_by_status": runs_by_status,
        "oee_records_by_source": oee_by_source,
        "data_gaps": {
            "active_equipment_without_oee": Equipment.objects.filter(active=True, oee_records__isnull=True).count(),
            "active_products_without_active_route": Product.objects.filter(active=True).exclude(routes__active=True).count(),
        },
        "notes": [
            "Indicadores calculados a partir dos dados cadastrados no sistema, sem estimativas.",
            "Meta × realizado, estoque disponível e gargalos ainda não estão disponíveis: dependem de módulos não implementados.",
        ],
    }
