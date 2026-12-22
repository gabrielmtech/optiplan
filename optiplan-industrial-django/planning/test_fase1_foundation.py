from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from planning.models import (
    Equipment,
    EquipmentAlias,
    ImportBatch,
    ImportIssue,
    OEERecord,
    PlanningScenario,
    Product,
    ProductRoute,
    RouteStep,
    RouteStepEquipment,
    ScenarioEquipment,
    ScenarioRouteSelection,
)


class Fase1FoundationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="planner", password="StrongPassword123!")
        self.product = Product.objects.create(official_code="942", name="Produto 942")
        self.eq1 = Equipment.objects.create(name="Linha 01", tag="TAG-01")
        self.eq2 = Equipment.objects.create(name="Linha 02", tag="TAG-02")

    def test_three_level_route_hierarchy_and_null_legacy_equipment(self):
        master = ProductRoute.objects.create(
            product=self.product,
            name="Mestre",
            route_kind=ProductRoute.RouteKind.MASTER,
            route_index="IDX-1",
            rota_considerada="Sim",
            status_rota="Ativa",
            rota_oficial="Sim",
            ref_considerar_rota="Sim",
            considera_na_meta_pcp="Não",
        )
        variant = ProductRoute.objects.create(
            product=self.product,
            name="Mestre",
            route_kind=ProductRoute.RouteKind.SIMULATION_VARIANT,
            is_operational_eligible=False,
        )
        self.assertNotEqual(master.pk, variant.pk)
        step = RouteStep.objects.create(route=master, sequence=10, stage="Envase", equipment=None)
        RouteStepEquipment.objects.create(
            step=step, equipment=self.eq1, role=RouteStepEquipment.Role.OFFICIAL, is_official=True,
            speed_units_hour=Decimal("1000"),
        )
        RouteStepEquipment.objects.create(
            step=step, equipment=self.eq2, role=RouteStepEquipment.Role.ALTERNATIVE, is_official=False,
            speed_units_hour=Decimal("850"),
        )
        self.assertEqual(step.eligible_equipments.count(), 2)
        self.assertIsNone(step.equipment)

    def test_equipment_tag_partial_unique_and_alias(self):
        Equipment.objects.create(name="Sem TAG A", tag="")
        Equipment.objects.create(name="Sem TAG B", tag="")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Equipment.objects.create(name="Duplicado", tag="TAG-01")
        alias = EquipmentAlias.objects.create(
            equipment=self.eq1,
            raw_name="LINHA 01 DIVERGENTE",
            normalized_name="linha 01 divergente",
            confirmed_by=self.user,
        )
        self.assertEqual(alias.equipment, self.eq1)

    def test_scenario_equipment_and_route_selection(self):
        scenario = PlanningScenario.objects.create(
            name="Cenário Teste",
            route_selection_mode=PlanningScenario.RouteSelectionMode.MASTER_AND_SELECTED,
        )
        route = ProductRoute.objects.create(
            product=self.product, name="Var 1",
            route_kind=ProductRoute.RouteKind.SIMULATION_VARIANT, is_operational_eligible=False,
        )
        se = ScenarioEquipment.objects.create(scenario=scenario, equipment=self.eq1, selected=True, source="Equipamentos__2")
        sr = ScenarioRouteSelection.objects.create(scenario=scenario, route=route, selected=True)
        self.assertTrue(se.selected)
        self.assertTrue(sr.selected)

    def test_oee_immutability_in_model_and_api(self):
        r1 = OEERecord.objects.create(
            equipment=self.eq1, value=Decimal("0.75000"), source=OEERecord.Source.MANUAL,
            created_by=self.user, justification="Carga inicial",
        )
        r1.value = Decimal("0.80000")
        with self.assertRaises(ValidationError):
            r1.save()
        with self.assertRaises(ValidationError):
            r1.delete()

        r2_invalid = OEERecord(
            equipment=self.eq1, value=Decimal("0.82000"), source=OEERecord.Source.MANUAL,
            supersedes=r1, created_by=self.user, justification="",
        )
        with self.assertRaises(ValidationError):
            r2_invalid.save()

        r2 = OEERecord.objects.create(
            equipment=self.eq1, value=Decimal("0.82000"), source=OEERecord.Source.MANUAL,
            supersedes=r1, created_by=self.user, justification="Ajuste de turno",
        )
        r1.refresh_from_db()
        self.assertFalse(r1.is_current)
        self.assertTrue(r2.is_current)

        client = APIClient()
        client.force_authenticate(user=self.user)
        self.assertEqual(client.patch(f"/api/oee/{r2.pk}/", {"value": "0.90000"}).status_code, 405)
        self.assertEqual(client.delete(f"/api/oee/{r2.pk}/").status_code, 405)

    def test_import_batch_and_issue(self):
        batch = ImportBatch.objects.create(filename="dezembro.xlsm", dry_run=True, sha256="abc123", created_by=self.user)
        issue = ImportIssue.objects.create(
            batch=batch, severity=ImportIssue.Severity.ERROR, code="EQUIPAMENTO_NAO_CADASTRADO",
            sheet_name="Tabela5", source_row=12, raw_identifier="EQ DIVERGENTE",
            message="Equipamento não encontrado.",
        )
        self.assertEqual(issue.resolution_status, ImportIssue.ResolutionStatus.PENDING)
