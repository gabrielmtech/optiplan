from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Count
from .models import Product, Equipment, ProductRoute, RouteStep, PlannedDowntime, OEERecord, PlanningScenario, EquipmentFlow
from .services.capacity import calculate_route_capacity

@login_required
def home(request):
    context = {
        "products": Product.objects.count(), "equipment": Equipment.objects.count(),
        "routes": ProductRoute.objects.count(), "route_steps": RouteStep.objects.count(),
        "downtimes": PlannedDowntime.objects.count(), "oee_records": OEERecord.objects.count(),
        "scenarios": PlanningScenario.objects.count(),
    }
    return render(request, "planning/home.html", context)

@login_required
def route_explorer(request):
    products = Product.objects.filter(active=True).order_by("official_code")
    selected = request.GET.get("product")
    product = products.filter(pk=selected).first() if selected else products.first()
    routes = product.routes.filter(active=True).prefetch_related("steps__equipment") if product else []
    return render(request, "planning/routes.html", {"products": products, "product": product, "routes": routes})

@login_required
def flow_map(request):
    equipment = Equipment.objects.filter(active=True).prefetch_related("production_lines").order_by("name")
    flows = EquipmentFlow.objects.filter(active=True).select_related("upstream", "downstream", "product")
    lines = []
    for item in equipment:
        lines.append({"equipment": item, "lines": list(item.production_lines.all()),
                      "incoming": item.incoming_flows.count(), "outgoing": item.outgoing_flows.count()})
    return render(request, "planning/flow_map.html", {"items": lines, "flows": flows})

@login_required
def oee_dashboard(request):
    records = OEERecord.objects.select_related("equipment").order_by("equipment__name", "source", "period", "shift")
    return render(request, "planning/oee.html", {"records": records, "count": records.count()})

@login_required
def capacity_dashboard(request):
    scenarios = PlanningScenario.objects.filter(active=True)
    scenario_id = request.GET.get("scenario")
    scenario = scenarios.filter(pk=scenario_id).first() if scenario_id else scenarios.first()
    products = Product.objects.filter(active=True).order_by("official_code")
    product_id = request.GET.get("product")
    product = products.filter(pk=product_id).first() if product_id else products.first()
    hours = request.GET.get("hours", "8")
    try: hours_value = max(0, min(float(hours), 744))
    except ValueError: hours_value = 8
    route = product.routes.filter(active=True).prefetch_related("steps__equipment", "steps__equipment__oee_records").first() if product else None
    results = calculate_route_capacity(route, scenario, hours_value) if route and scenario else []
    return render(request, "planning/capacity.html", {
        "scenarios": scenarios, "scenario": scenario, "products": products, "product": product,
        "hours": hours_value, "results": results,
    })
