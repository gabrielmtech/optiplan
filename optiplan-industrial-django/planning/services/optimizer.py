from decimal import Decimal
from django.db import transaction
from planning.models import (OptimizationRun, OptimizationAllocation, ProductDemand,
    InventoryItem, PurchaseOrder, OEERecord, EquipmentSetup, CapacityOverride)
from planning.services.capacity import selected_oee

def _available_hours(equipment, run):
    override = CapacityOverride.objects.filter(
        equipment=equipment, period_start__date__lte=run.period_end,
        period_end__date__gte=run.period_start
    ).order_by("-period_start").first()
    return override.available_hours if override else run.available_hours

@transaction.atomic
def execute_heuristic(run):
    run.status = OptimizationRun.Status.RUNNING
    run.save(update_fields=["status", "updated_at"])
    OptimizationAllocation.objects.filter(run=run).delete()
    demands = list(ProductDemand.objects.filter(
        period_start__lte=run.period_end, period_end__gte=run.period_start,
        product__active=True
    ).select_related("product").order_by("priority", "period_start", "product__official_code"))
    if not demands:
        run.status = OptimizationRun.Status.PARTIAL
        run.warnings = ["Nenhuma demanda cadastrada para o período."]
        run.result = {"produced_quantity": 0, "unmet_quantity": 0, "allocations": []}
        run.save()
        return run

    warnings, allocations, equipment_remaining = [], [], {}
    total_demand = Decimal("0")
    total_planned = Decimal("0")
    unmet = Decimal("0")
    seq = 0

    for demand in demands:
        product = demand.product
        qty_demand = Decimal(demand.quantity)
        total_demand += qty_demand
        stock = InventoryItem.objects.filter(product=product, kind=InventoryItem.Kind.FINISHED,
                                             as_of__lte=run.period_end).order_by("-as_of").first()
        available_stock = Decimal(stock.quantity) if stock else Decimal("0")
        net_demand = max(Decimal("0"), qty_demand - available_stock)
        route = product.routes.filter(active=True).prefetch_related("steps__equipment").first()
        if not route:
            warnings.append(f"{product.official_code}: sem rota ativa.")
            unmet += net_demand
            continue
        steps = list(route.steps.all())
        if not steps:
            warnings.append(f"{product.official_code}: rota sem etapas.")
            unmet += net_demand
            continue

        step_caps = []
        missing = False
        for step in steps:
            equipment = step.equipment
            oee, source = selected_oee(equipment, run.scenario)
            speed = step.speed_units_hour
            if oee is None or speed is None or speed <= 0:
                warnings.append(f"{product.official_code} / {equipment.name}: OEE ou velocidade ausente ({source}).")
                missing = True
                break
            hours = Decimal(_available_hours(equipment, run))
            setup = EquipmentSetup.objects.filter(equipment=equipment, to_product=product).first()
            setup_minutes = setup.duration_minutes if setup else (equipment.setup_minutes or 0)
            hours = max(Decimal("0"), hours - Decimal(setup_minutes) / Decimal("60"))
            effective = hours * oee
            if step.utilization is not None:
                effective *= step.utilization
            cap = effective * speed
            # Shared equipment is one physical resource: subtract prior planned hours.
            remaining = equipment_remaining.get(equipment.pk, hours)
            cap_by_remaining = max(Decimal("0"), remaining * oee * speed)
            cap = min(cap, cap_by_remaining)
            step_caps.append((step, cap, speed, oee, hours))
        if missing:
            unmet += net_demand
            continue
        route_capacity = min(x[1] for x in step_caps) if step_caps else Decimal("0")
        planned = min(net_demand, route_capacity)
        if planned <= 0:
            unmet += net_demand
            continue
        for step, cap, speed, oee, hours in step_caps:
            required_hours = planned / (speed * oee) if speed * oee else Decimal("0")
            equipment_remaining[step.equipment_id] = max(Decimal("0"), equipment_remaining.get(step.equipment_id, hours) - required_hours)
            seq += 1
            allocations.append(OptimizationAllocation(
                run=run, product=product, route_step=step, equipment=step.equipment,
                planned_quantity=planned, required_hours=required_hours, sequence=seq,
                notes="Alocação heurística preliminar; recurso compartilhado descontado globalmente."
            ))
        total_planned += planned
        unmet += max(Decimal("0"), net_demand - planned)

    OptimizationAllocation.objects.bulk_create(allocations)
    run.result = {
        "total_demand": str(total_demand),
        "planned_quantity": str(total_planned),
        "unmet_quantity": str(unmet),
        "equipment_resources_used": len(equipment_remaining),
        "allocation_count": len(allocations),
        "method": "greedy_route_bottleneck",
    }
    run.warnings = warnings
    run.status = OptimizationRun.Status.COMPLETED if not warnings and unmet == 0 else OptimizationRun.Status.PARTIAL
    run.save()
    return run

def execute_run(run, mode=None, objective=None, solver=None):
    if mode in ("parity", "operational") or run.engine == OptimizationRun.Engine.CPSAT:
        from planning.services.engine_adapter import execute_optiplan_engine
        resolved_mode = mode or "operational"
        resolved_obj = objective or (run.objective if run.objective in ("legacy", "units", "value") else "units")
        resolved_solver = solver or "highs_direct"
        return execute_optiplan_engine(
            run,
            mode=resolved_mode,
            objective=resolved_obj,
            solver=resolved_solver,
        )
    return execute_heuristic(run)
