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
    records = OEERecord.objects.filter(equipment=equipment, source=source).order_by(
        F("reference_date").desc(nulls_last=True), "-created_at")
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
    for step in route.steps.select_related("equipment").all():
        oee, source_label = selected_oee(step.equipment, scenario)
        speed = step.speed_units_hour
        effective_hours = Decimal(str(available_hours)) * oee if oee is not None else None
        capacity = effective_hours * speed if effective_hours is not None and speed else None
        if capacity is not None and step.utilization is not None:
            capacity *= step.utilization
        results.append({
            "step": step, "oee": oee, "oee_percent": (oee * Decimal("100")) if oee is not None else None, "oee_source": source_label,
            "effective_hours": effective_hours, "capacity": capacity,
            "missing": (oee is None or speed is None or speed <= 0),
        })
    return results
