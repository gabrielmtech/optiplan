from decimal import Decimal
from django.db.models import F
from planning.models import OEERecord, RouteStep

SOURCE_MAP = {
    "cogtive": OEERecord.Source.COGTIVE,
    "plan_2026": OEERecord.Source.PLAN_2026,
    "historical": OEERecord.Source.HISTORICAL,
    "manual": OEERecord.Source.MANUAL,
}

def selected_oee(equipment, scenario):
    source = SOURCE_MAP.get(scenario.oee_reference)
    if not source:
        return None, "Referência de OEE não reconhecida"
    # Registros sem data de referência vão por último em qualquer banco. No PostgreSQL,
    # "DESC" coloca NULL primeiro por padrão, o que fazia um registro sem data vencer um datado.
    records = OEERecord.objects.filter(
        equipment=equipment, source=source, superseded_by__isnull=True
    ).order_by(F("reference_date").desc(nulls_last=True), "-created_at")
    if scenario.period:
        exact = records.filter(period=scenario.period)
        if exact.exists(): records = exact
    record = records.first()
    if record:
        return record.value, f"{record.get_source_display()} · {record.period or 'sem período'} · {record.shift or 'sem turno'}"
    if scenario.oee_reference == "manual" and equipment.oee is not None:
        return equipment.oee, "OEE cadastrado diretamente no equipamento"
    return None, "Sem OEE cadastrado para esta referência"

def calculate_route_capacity(route, scenario, available_hours):
    results = []
    for step in route.steps.select_related("equipment").prefetch_related("eligible_equipments__equipment").all():
        assignments = list(step.eligible_equipments.filter(active=True))
        if assignments:
            primary = next((a for a in assignments if a.is_official), assignments[0])
            eq = primary.equipment
            speed = primary.speed_units_hour
            utilization = primary.utilization
        else:
            eq = step.equipment
            speed = step.speed_units_hour
            utilization = step.utilization
        if not eq:
            results.append({
                "step": step, "oee": None, "oee_percent": None, "oee_source": "Sem equipamento associado",
                "effective_hours": None, "capacity": None, "missing": True,
            })
            continue
        oee, source_label = selected_oee(eq, scenario)
        effective_hours = Decimal(str(available_hours)) * oee if oee is not None else None
        capacity = effective_hours * speed if effective_hours is not None and speed else None
        if capacity is not None and utilization is not None:
            capacity *= utilization
        results.append({
            "step": step, "oee": oee, "oee_percent": (oee * Decimal("100")) if oee is not None else None, "oee_source": source_label,
            "effective_hours": effective_hours, "capacity": capacity,
            "missing": (oee is None or speed is None or speed <= 0),
        })
    return results
