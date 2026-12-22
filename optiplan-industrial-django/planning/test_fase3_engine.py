import datetime as dt
import os
import unittest
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from planning.models import (
    Equipment,
    OEERecord,
    OptimizationRun,
    PlanningScenario,
    Product,
    ProductDemand,
    ProductRoute,
    RouteStep,
    RouteStepEquipment,
)
from planning.services.engine_adapter import execute_optiplan_engine
from planning.services.importing.importer_b2 import import_v10_workbook

XLSM_PATH = os.environ.get("OPTIPLAN_DEZ_XLSM", "/tmp/dezembro.xlsm")


class Fase3EngineIntegrationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="opt_user", password="StrongPassword123!")
        self.scenario = PlanningScenario.objects.create(
            name="Cenário Motor B2",
            oee_reference=PlanningScenario.OEEReference.IMPORT if hasattr(PlanningScenario.OEEReference, "IMPORT") else PlanningScenario.OEEReference.COGTIVE,
            route_selection_mode=PlanningScenario.RouteSelectionMode.MASTER_AND_SELECTED,
        )
        # Usaremos source=cogtive no OEE para alinhar com PlanningScenario.OEEReference.COGTIVE
        self.eq1 = Equipment.objects.create(name="Envasadora A", tag="ENV-A", hours_available=Decimal("160"))
        self.eq2 = Equipment.objects.create(name="Envasadora B", tag="ENV-B", hours_available=Decimal("160"))
        OEERecord.objects.create(
            equipment=self.eq1, value=Decimal("0.80000"), source=OEERecord.Source.COGTIVE,
            created_by=self.user, justification="Base",
        )
        OEERecord.objects.create(
            equipment=self.eq2, value=Decimal("0.75000"), source=OEERecord.Source.COGTIVE,
            created_by=self.user, justification="Base",
        )
        self.prod = Product.objects.create(official_code="942", name="Produto 942")
        master = ProductRoute.objects.create(
            product=self.prod, name="Mestre", route_kind=ProductRoute.RouteKind.MASTER, route_index="1",
        )
        step = RouteStep.objects.create(route=master, sequence=10, stage="Envase", equipment=None)
        RouteStepEquipment.objects.create(
            step=step, equipment=self.eq1, role=RouteStepEquipment.Role.OFFICIAL, is_official=True,
            speed_units_hour=Decimal("100"), standard_batch=Decimal("100"),
        )
        RouteStepEquipment.objects.create(
            step=step, equipment=self.eq2, role=RouteStepEquipment.Role.ALTERNATIVE, is_official=False,
            speed_units_hour=Decimal("120"), standard_batch=Decimal("100"),
        )
        ProductDemand.objects.create(
            product=self.prod, period_start=dt.date(2026, 12, 1), period_end=dt.date(2026, 12, 31),
            quantity=Decimal("500"), priority=1,
        )

    def test_operational_and_parity_modes_via_adapter_and_api(self):
        run_op = OptimizationRun.objects.create(
            scenario=self.scenario,
            engine=OptimizationRun.Engine.CPSAT,
            objective="units",
            period_start=dt.date(2026, 12, 1),
            period_end=dt.date(2026, 12, 31),
            available_hours=Decimal("160"),
        )
        res_op = execute_optiplan_engine(run_op, mode="operational", objective="units", solver="highs_direct")
        self.assertIn(res_op.status, (OptimizationRun.Status.COMPLETED, OptimizationRun.Status.PARTIAL))
        self.assertGreater(res_op.allocations.count(), 0)
        self.assertEqual(res_op.result["mode"], "operational")
        self.assertEqual(res_op.result["totals"]["volume_planejado_caixas"], 500.0)
        self.assertIn("equipment_load", res_op.result)
        self.assertIn("demand_coverage", res_op.result)
        self.assertIn("timeline", res_op.result)

        # Via API execute endpoint em modo parity
        client = APIClient()
        client.force_authenticate(user=self.user)
        run_par = OptimizationRun.objects.create(
            scenario=self.scenario,
            engine=OptimizationRun.Engine.CPSAT,
            objective="units",
            period_start=dt.date(2026, 12, 1),
            period_end=dt.date(2026, 12, 31),
            available_hours=Decimal("160"),
        )
        resp = client.post(
            f"/api/optimization-runs/{run_par.pk}/execute/",
            {"mode": "parity", "objective": "units", "solver": "highs_direct"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["result"]["mode"], "parity")
        self.assertEqual(resp.data["result"]["totals"]["volume_planejado_caixas"], 500.0)

    @unittest.skipUnless(os.path.exists(XLSM_PATH), f"Planilha V10 não encontrada em {XLSM_PATH}")
    def test_v10_imported_data_in_parity_mode(self):
        scenario = PlanningScenario.objects.create(
            name="Cenário Dezembro V10",
            oee_reference=PlanningScenario.OEEReference.MANUAL,
            route_selection_mode=PlanningScenario.RouteSelectionMode.VARIANTS_ONLY,
        )
        import_v10_workbook(XLSM_PATH, user=self.user, scenario=scenario)
        # Cria demandas para produtos 942, 941 e 1859
        for code, qty in (("942", "200"), ("941", "150"), ("1859", "100")):
            p = Product.objects.get(official_code=code)
            ProductDemand.objects.create(
                product=p, period_start=dt.date(2026, 12, 1), period_end=dt.date(2026, 12, 31),
                quantity=Decimal(qty), priority=1,
            )
        run = OptimizationRun.objects.create(
            scenario=scenario,
            engine=OptimizationRun.Engine.CPSAT,
            objective="units",
            period_start=dt.date(2026, 12, 1),
            period_end=dt.date(2026, 12, 31),
            available_hours=Decimal("160"),
        )
        res = execute_optiplan_engine(run, mode="parity", objective="units", solver="highs_direct")
        self.assertIn(res.status, (OptimizationRun.Status.COMPLETED, OptimizationRun.Status.PARTIAL))
        self.assertIn("engine_version", res.result)
        self.assertIn("input_fingerprint", res.result)
