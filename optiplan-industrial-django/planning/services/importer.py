from decimal import Decimal, InvalidOperation
from pathlib import Path
import pandas as pd
from django.db import transaction
from planning.models import Product, Equipment, ProductRoute, RouteStep, ImportBatch, OEERecord, PlanningScenario

def clean_text(value):
    if pd.isna(value): return ""
    return str(value).strip()

def clean_code(value):
    if pd.isna(value): return ""
    if isinstance(value, float) and value.is_integer(): return str(int(value))
    value = str(value).strip()
    return value[:-2] if value.endswith(".0") else value

def decimal_or_none(value):
    if pd.isna(value) or value == "": return None
    try: return Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError): return None

def find_column(df, name, required=True):
    for col in df.columns:
        if str(col).strip().casefold() == name.casefold(): return col
    if required: raise ValueError(f"Coluna obrigatória não encontrada: {name}")
    return None

@transaction.atomic
def import_workbook(path):
    products_df = pd.read_excel(path, sheet_name="Produtos", header=2)
    routes_df = pd.read_excel(path, sheet_name="Rotas", header=1)
    equipment_df = pd.read_excel(path, sheet_name="Equipamentos", header=2)
    pcols = {n: find_column(products_df, n) for n in ["Codigo", "Codigo Oficial", "Produto", "Familia"]}
    rcols = {n: find_column(routes_df, n) for n in ["Etapa", "Sequencia Interna Etapa", "Equipamento", "Codigo PA", "Decricao"]}
    for n in ["Velocidade unidades / hrs", "Velocidade Und/Hs", "Lote Padrao", "Utilizacao"]:
        rcols[n] = find_column(routes_df, n, required=False)
    ecols = {n: find_column(equipment_df, n) for n in ["Equipamento"]}
    for n in ["Site", "Setor", "Etapa", "Periodo", "Turno", "OEE COGTIVE"]:
        ecols[n] = find_column(equipment_df, n, required=False)

    batch = ImportBatch.objects.create(filename=Path(path).name, status="processing")
    product_map = {}
    for _, row in products_df.iterrows():
        code = clean_code(row[pcols["Codigo Oficial"]]) or clean_code(row[pcols["Codigo"]])
        name = clean_text(row[pcols["Produto"]])
        if not code or not name: continue
        product, created = Product.objects.update_or_create(official_code=code, defaults={
            "code": clean_code(row[pcols["Codigo"]]), "name": name,
            "family": clean_text(row[pcols["Familia"]]), "source": "excel"})
        product_map[code] = product
        if created: batch.products_created += 1
        else: batch.products_updated += 1

    equipment_map = {}
    for _, row in equipment_df.iterrows():
        name = clean_text(row[ecols["Equipamento"]])
        if not name: continue
        equipment, created = Equipment.objects.get_or_create(name=name, defaults={"source": "excel"})
        changed = False
        for field, col in [("site", ecols["Site"]), ("sector", ecols["Setor"]), ("stage", ecols["Etapa"])]:
            if col and clean_text(row[col]) and getattr(equipment, field) != clean_text(row[col]):
                setattr(equipment, field, clean_text(row[col])); changed = True
        if changed: equipment.save()
        equipment_map[name.casefold()] = equipment
        if created: batch.equipment_created += 1

    for name in routes_df[rcols["Equipamento"]].dropna().map(clean_text).unique():
        if not name: continue
        equipment, created = Equipment.objects.get_or_create(name=name, defaults={"source": "excel"})
        equipment_map[name.casefold()] = equipment
        if created: batch.equipment_created += 1

    # Importa somente valores COGTIVE efetivamente preenchidos. Cada linha preserva período e turno.
    if ecols["OEE COGTIVE"]:
        for _, row in equipment_df.iterrows():
            name = clean_text(row[ecols["Equipamento"]])
            value = decimal_or_none(row[ecols["OEE COGTIVE"]])
            if not name or value is None: continue
            if value > 1 and value <= 100: value = value / Decimal("100")
            if value < 0 or value > 1: 
                batch.errors.append(f"OEE COGTIVE fora do intervalo em {name}: {value}")
                continue
            equipment = equipment_map.get(name.casefold())
            if not equipment: continue
            period = clean_text(row[ecols["Periodo"]]) if ecols["Periodo"] else ""
            shift = clean_text(row[ecols["Turno"]]) if ecols["Turno"] else ""
            record, created = OEERecord.objects.get_or_create(
                equipment=equipment, source=OEERecord.Source.COGTIVE,
                period=period, shift=shift, value=value, imported_batch=batch)
            if created: batch.oee_created += 1

    grouped = {}
    for _, row in routes_df.iterrows():
        code = clean_code(row[rcols["Codigo PA"]])
        equipment_name = clean_text(row[rcols["Equipamento"]])
        stage = clean_text(row[rcols["Etapa"]])
        sequence = decimal_or_none(row[rcols["Sequencia Interna Etapa"]])
        if not code or not equipment_name or not stage or sequence is None: continue
        product = product_map.get(code) or Product.objects.filter(official_code=code).first()
        if not product:
            product = Product.objects.create(official_code=code, name=clean_text(row[rcols["Decricao"]]) or f"Produto {code}", source="routes")
            product_map[code] = product
            batch.products_created += 1
        grouped[product.pk] = product

    steps_created = 0
    for product in grouped.values():
        route, _ = ProductRoute.objects.get_or_create(product=product, name="Rota principal", defaults={"source": "excel"})
        RouteStep.objects.filter(route=route).delete()
        rows = routes_df[routes_df[rcols["Codigo PA"]].map(clean_code) == product.official_code]
        for idx, row in rows.iterrows():
            equipment_name = clean_text(row[rcols["Equipamento"]])
            stage = clean_text(row[rcols["Etapa"]])
            sequence = decimal_or_none(row[rcols["Sequencia Interna Etapa"]])
            if not equipment_name or not stage or sequence is None: continue
            equipment = equipment_map.get(equipment_name.casefold())
            if not equipment: continue
            speed = None
            for speed_col in [rcols["Velocidade unidades / hrs"], rcols["Velocidade Und/Hs"]]:
                if speed_col:
                    speed = decimal_or_none(row[speed_col])
                    if speed is not None and speed > 0:
                        break
            batch_size = decimal_or_none(row[rcols["Lote Padrao"]]) if rcols["Lote Padrao"] else None
            utilization = decimal_or_none(row[rcols["Utilizacao"]]) if rcols["Utilizacao"] else None
            if utilization is not None and utilization > 1 and utilization <= 100:
                utilization = utilization / Decimal("100")
            RouteStep.objects.create(route=route, sequence=int(sequence), stage=stage,
                equipment=equipment, speed_units_hour=speed, standard_batch=batch_size,
                utilization=utilization, source_row=int(idx)+3)
            steps_created += 1

    batch.routes_created = len(grouped)
    batch.route_steps_created = steps_created
    batch.status = "completed"
    batch.save()
    if batch.oee_created:
        PlanningScenario.objects.get_or_create(
            name="Teste COGTIVE - Meta Setembro",
            defaults={
                "oee_reference": PlanningScenario.OEEReference.COGTIVE,
                "period": "Meta Setembro",
                "description": "Cenário inicial criado pela importação dos valores COGTIVE da planilha."
            },
        )
    return batch
