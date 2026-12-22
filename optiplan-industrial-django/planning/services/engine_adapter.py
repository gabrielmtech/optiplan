"""Adaptador desacoplado: PostgreSQL (B2) -> optiplan_engine.DataSet -> EngineResponse -> PostgreSQL."""
from __future__ import annotations

import datetime as dt
import itertools
from collections import defaultdict
from decimal import Decimal

from optiplan_engine import ENGINE_VERSION
from optiplan_engine.contracts import EngineRequest
from optiplan_engine.model import (
    CalendarSpec,
    DataSet,
    DemandRow,
    EquipmentSpec,
    ShiftDef,
    StageRow,
    VariableSpec,
)
from optiplan_engine.scenario_engine.orchestrator import run as run_optiplan_engine

from planning.models import (
    CapacityOverride,
    Equipment,
    EquipmentSetup,
    EquipmentShift,
    Holiday,
    InventoryItem,
    OptimizationAllocation,
    OptimizationRun,
    PlanningScenario,
    ProductDemand,
    ProductRoute,
    ScenarioEquipment,
    ScenarioRouteSelection,
)
from planning.services.capacity import selected_oee


def _eligible_routes_for_scenario(product, scenario: PlanningScenario, mode: str) -> list[ProductRoute]:
    """Seleciona rotas do produto conforme o modo e a política explícita do cenário."""
    qs = product.routes.filter(active=True).prefetch_related(
        "steps__equipment", "steps__eligible_equipments__equipment"
    )
    selected_ids = set(
        ScenarioRouteSelection.objects.filter(scenario=scenario, selected=True).values_list("route_id", flat=True)
    )
    excluded_ids = set(
        ScenarioRouteSelection.objects.filter(scenario=scenario, selected=False).values_list("route_id", flat=True)
    )

    if mode == "parity":
        # No modo paridade V10, prioriza variantes Rotas_Abertas selecionadas (ou do produto) se existirem; senão mestre.
        variants = [r for r in qs if r.route_kind == ProductRoute.RouteKind.SIMULATION_VARIANT and r.id not in excluded_ids]
        if selected_ids:
            sel_vars = [r for r in variants if r.id in selected_ids]
            if sel_vars:
                return sel_vars
        if variants:
            return variants
        return [r for r in qs if r.route_kind == ProductRoute.RouteKind.MASTER and r.is_operational_eligible]

    # Modo operacional: respeita scenario.route_selection_mode
    rsm = scenario.route_selection_mode
    out = []
    for r in qs:
        if r.id in excluded_ids:
            continue
        if rsm == PlanningScenario.RouteSelectionMode.MASTER_ONLY:
            if r.route_kind == ProductRoute.RouteKind.MASTER and r.is_operational_eligible:
                out.append(r)
        elif rsm == PlanningScenario.RouteSelectionMode.MASTER_AND_SELECTED:
            if (r.route_kind == ProductRoute.RouteKind.MASTER and r.is_operational_eligible) or (r.id in selected_ids):
                out.append(r)
        elif rsm == PlanningScenario.RouteSelectionMode.VARIANTS_ONLY:
            if r.route_kind == ProductRoute.RouteKind.SIMULATION_VARIANT and (not selected_ids or r.id in selected_ids):
                out.append(r)
    return out


def _build_calendar(run: OptimizationRun, equipments: list[Equipment]) -> tuple[CalendarSpec, list[str]]:
    """Constrói CalendarSpec a partir de EquipmentShift/Holiday ou fallback explícito por horas disponíveis."""
    alerts = []
    holidays = list(Holiday.objects.values_list("date", flat=True))
    shifts_qs = EquipmentShift.objects.filter(equipment__in=equipments)
    shifts = {}
    if shifts_qs.exists():
        for sh in shifts_qs:
            if sh.regime not in shifts:
                hours = 8.0
                if sh.start_time and sh.end_time:
                    t1 = dt.datetime.combine(dt.date.today(), sh.start_time)
                    t2 = dt.datetime.combine(dt.date.today(), sh.end_time)
                    if t2 <= t1:
                        t2 += dt.timedelta(days=1)
                    hours = (t2 - t1).total_seconds() / 3600.0
                shifts[sh.regime] = ShiftDef(
                    name=sh.regime,
                    hours=hours,
                    skip_holidays=True,
                    skip_sunday=sh.regime != EquipmentShift.Regime.TWELVE_36,
                    skip_saturday=sh.regime == EquipmentShift.Regime.ADMIN,
                )
    else:
        days = max(1, (run.period_end - run.period_start).days + 1)
        daily_hours = float(run.available_hours) / days
        shifts["PADRAO"] = ShiftDef(
            name="PADRAO",
            hours=daily_hours,
            skip_holidays=False,
            skip_sunday=False,
            skip_saturday=False,
        )
        alerts.append(
            f"Sem EquipmentShift cadastrado: calendário operacional derivado de {run.available_hours}h "
            f"distribuídas em {days} dia(s) ({daily_hours:.2f}h/dia)."
        )
    return CalendarSpec(
        start=run.period_start,
        end=run.period_end,
        shifts=shifts,
        exceptions=[],
        holidays=holidays,
    ), alerts


def build_dataset_from_db(run: OptimizationRun, mode: str = "operational") -> tuple[DataSet, dict, list[str]]:
    """Converte dados do PostgreSQL para optiplan_engine.DataSet."""
    scenario = run.scenario
    alerts = []

    # 1. Equipamentos do cenário (ScenarioEquipment se existir, senão todos ativos)
    scen_eq_qs = ScenarioEquipment.objects.filter(scenario=scenario, selected=True).select_related("equipment")
    if scen_eq_qs.exists():
        equipments = [se.equipment for se in scen_eq_qs if se.equipment.active]
    else:
        equipments = list(Equipment.objects.filter(active=True))

    calendar, cal_alerts = _build_calendar(run, equipments)
    alerts.extend(cal_alerts)

    eq_specs: dict[str, EquipmentSpec] = {}
    eq_by_id = {}
    oee_sources = {}
    for eq in equipments:
        eq_by_id[eq.id] = eq
        oee_val, oee_label = selected_oee(eq, scenario)
        oee_float = float(oee_val) if oee_val is not None else 0.0
        oee_sources[eq.name] = {"oee": oee_float, "source": oee_label}
        override = CapacityOverride.objects.filter(
            equipment=eq,
            period_start__date__lte=run.period_end,
            period_end__date__gte=run.period_start,
        ).order_by("-period_start").first()
        horas_disp = float(override.available_hours) if override else float(eq.hours_available or run.available_hours)
        horas_deb = float(eq.hours_debit or 0)
        tempo_efetivo = max(0.0, (horas_disp - horas_deb) * oee_float)
        turno = eq.shift_regime if eq.shift_regime in calendar.shifts else next(iter(calendar.shifts.keys()))
        eq_specs[eq.name] = EquipmentSpec(
            name=eq.name,
            stage=eq.stage or "",
            oee=oee_float,
            horas_disp=horas_disp,
            horas_debito=horas_deb,
            tempo_efetivo=tempo_efetivo,
            turno=turno,
            setup_h=float(eq.setup_h) if eq.setup_h is not None else (float(eq.setup_minutes or 0) / 60.0),
            troca_h=float(eq.troca_h) if eq.troca_h is not None else 0.0,
            campanha_lotes=float(eq.campaign_lots) if eq.campaign_lots is not None else None,
        )

    # 2. Demandas e estoque
    demands_qs = ProductDemand.objects.filter(
        period_start__lte=run.period_end,
        period_end__gte=run.period_start,
        product__active=True,
    ).select_related("product").order_by("priority", "period_start", "product__official_code")

    demand_rows: list[DemandRow] = []
    stages: list[StageRow] = []
    variables: list[VariableSpec] = []
    route_map = {}  # (product_code, route_int) -> {"product": Product, "route": ProductRoute, "assignments": [...]}

    next_route_int = defaultdict(lambda: 1)

    for idx_d, d in enumerate(demands_qs):
        prod = d.product
        stock = InventoryItem.objects.filter(
            product=prod, kind=InventoryItem.Kind.FINISHED, as_of__lte=run.period_end
        ).order_by("-as_of").first()
        avail_stock = Decimal(stock.quantity) if stock else Decimal("0")
        net_qty = max(Decimal("0"), Decimal(d.quantity) - avail_stock)
        if net_qty <= 0:
            continue

        demand_rows.append(DemandRow(
            product=prod.official_code,
            demand_boxes=float(net_qty),
            boxes_per_unit=1.0,
            row=idx_d,
        ))

        routes = _eligible_routes_for_scenario(prod, scenario, mode)
        if not routes:
            alerts.append(f"Produto {prod.official_code}: sem rota elegível para o modo '{mode}'.")
            continue

        for route in routes:
            steps = list(route.steps.order_by("sequence"))
            if not steps:
                continue

            # Constrói opções por etapa (todos os equipamentos elegíveis de RouteStepEquipment)
            per_step_options = []
            valid_route = True
            for step in steps:
                assigns = [a for a in step.eligible_equipments.all() if a.active and a.equipment_id in eq_by_id]
                if assigns:
                    per_step_options.append(assigns)
                elif step.equipment_id and step.equipment_id in eq_by_id:
                    per_step_options.append([step])
                else:
                    valid_route = False
                    break

            if not valid_route or not per_step_options:
                continue

            # No modo operacional, expande combinações de equipamentos alternativos (limitado a 16 por rota para evitar explosão)
            combos = list(itertools.product(*per_step_options))[:16]
            for combo in combos:
                r_int = None
                if len(combos) == 1 and route.route_index.isdigit():
                    r_int = int(route.route_index)
                else:
                    r_int = next_route_int[prod.official_code]
                    next_route_int[prod.official_code] += 1

                lot_vals = [float(a.standard_batch) for a in combo if a.standard_batch and a.standard_batch > 0]
                lot_size = lot_vals[0] if lot_vals else 1.0
                route_map[(prod.official_code, r_int)] = {
                    "product": prod,
                    "route": route,
                    "assignments": combo,
                }
                for step_obj, assign in zip(steps, combo):
                    eq = assign.equipment
                    setup_rule = EquipmentSetup.objects.filter(equipment=eq, to_product=prod).first()
                    setup_h = (setup_rule.duration_minutes / 60.0) if setup_rule else (eq_specs[eq.name].setup_h or 0.0)
                    stages.append(StageRow(
                        product=prod.official_code,
                        route=r_int,
                        stage=step_obj.stage,
                        equipment=eq.name,
                        speed=float(assign.speed_units_hour or 0),
                        lot=float(assign.standard_batch or lot_size),
                        campaign=float(eq_specs[eq.name].campanha_lotes or 1.0),
                        setup_h=setup_h,
                        troca_h=float(eq_specs[eq.name].troca_h or 0.0),
                        official=getattr(assign, "is_official", True),
                    ))
                variables.append(VariableSpec(
                    idx=len(variables),
                    product=prod.official_code,
                    route=r_int,
                    lot=lot_size,
                    price=1.0,
                    pendencia=1.0,
                    aj=1.0,
                ))

    ds = DataSet(
        source=f"postgresql:scenario:{scenario.id}",
        equipment=eq_specs,
        stages=stages,
        variables=variables,
        demand=demand_rows,
        calendar=calendar,
        meta={
            "contagens": {
                "equipamentos": len(eq_specs),
                "demandas": len(demand_rows),
                "rotas_candidatas": len(variables),
                "etapas": len(stages),
            },
            "cenario": scenario.name,
        },
    )
    return ds, {"route_map": route_map, "oee_sources": oee_sources, "eq_by_name": {e.name: e for e in equipments}}, alerts


def execute_optiplan_engine(
    run: OptimizationRun,
    *,
    mode: str = "operational",
    objective: str = "units",
    solver: str = "highs_direct",
) -> OptimizationRun:
    """Executa o motor optiplan_engine (parity ou operational) e persiste resultado no PostgreSQL."""
    run.status = OptimizationRun.Status.RUNNING
    run.save(update_fields=["status", "updated_at"])
    OptimizationAllocation.objects.filter(run=run).delete()

    ds, ctx, adapter_alerts = build_dataset_from_db(run, mode=mode)
    if not ds.demand or not ds.variables:
        run.status = OptimizationRun.Status.PARTIAL
        run.warnings = adapter_alerts + ["Dados insuficientes no banco (demandas ou rotas elegíveis ausentes) para executar o motor."]
        run.result = {
            "engine_version": ENGINE_VERSION,
            "mode": mode,
            "objective": objective,
            "solver": solver,
            "totals": {"demanda_caixas": 0, "volume_planejado_caixas": 0, "cobertura": None},
            "plan": [],
            "equipment_load": [],
            "demand_coverage": [],
        }
        run.save()
        return run

    req = EngineRequest(
        mode=mode,
        dataset=ds,
        data_policy="normalized" if mode == "parity" else "as_is",
        objective=objective,
        solver=solver,
        scenario_id=str(run.scenario_id),
    )
    resp = run_optiplan_engine(req)
    resp_dict = resp.to_dict()

    # Persiste alocações no PostgreSQL
    allocs = []
    seq = 0
    for row in resp_dict.get("plan", []):
        key = (row["produto"], row["rota"])
        meta = ctx["route_map"].get(key)
        if not meta:
            continue
        prod = meta["product"]
        route = meta["route"]
        steps = list(route.steps.order_by("sequence"))
        vol = Decimal(str(row.get("volume_caixas", 0)))
        for step_obj, assign in zip(steps, meta["assignments"]):
            eq = assign.equipment
            speed = Decimal(str(assign.speed_units_hour or 0))
            oee_val = Decimal(str(ctx["oee_sources"].get(eq.name, {}).get("oee", 0)))
            req_hours = (vol / (speed * oee_val)) if (speed > 0 and oee_val > 0) else Decimal("0")
            seq += 1
            allocs.append(OptimizationAllocation(
                run=run,
                product=prod,
                route_step=step_obj,
                equipment=eq,
                planned_quantity=vol,
                required_hours=req_hours.quantize(Decimal("0.0001")),
                sequence=seq,
                notes=f"optiplan_engine ({mode}) | rota={route.name} | IndiceRota={route.route_index or '-'}",
            ))

    OptimizationAllocation.objects.bulk_create(allocs)

    run.result = {
        "engine_version": resp_dict.get("engine_version", ENGINE_VERSION),
        "input_fingerprint": resp_dict.get("input_fingerprint", ""),
        "mode": mode,
        "objective": objective,
        "solver": resp_dict.get("solver", {}),
        "oee_reference": resp_dict.get("oee_reference", ""),
        "oee_sources": ctx["oee_sources"],
        "totals": resp_dict.get("totals", {}),
        "plan": resp_dict.get("plan", []),
        "equipment_load": resp_dict.get("equipment_load", []),
        "demand_coverage": resp_dict.get("demand_coverage", []),
        "validation": resp_dict.get("validation", {}),
        "explanation": resp_dict.get("explanation", {}),
        "timeline": resp_dict.get("timeline", {}),
        "issues": resp_dict.get("issues", []),
    }
    run.warnings = adapter_alerts + resp_dict.get("alerts", [])
    if resp.status == "ok":
        run.status = OptimizationRun.Status.COMPLETED
    elif resp.status == "partial":
        run.status = OptimizationRun.Status.PARTIAL
    else:
        run.status = OptimizationRun.Status.FAILED
        run.error_message = resp.message
    run.save()
    return run
