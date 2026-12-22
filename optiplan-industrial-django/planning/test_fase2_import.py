import os
import unittest
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from planning.models import (
    Equipment,
    EquipmentAlias,
    ImportBatch,
    ImportIssue,
    OEERecord,
    Product,
    ProductRoute,
    RouteStep,
    RouteStepEquipment,
    ScenarioEquipment,
)
from planning.services.importing.importer_b2 import import_v10_workbook, preview_v10_workbook

XLSM_PATH = os.environ.get("OPTIPLAN_DEZ_XLSM", "/tmp/dezembro.xlsm")


@unittest.skipUnless(os.path.exists(XLSM_PATH), f"Planilha V10 não encontrada em {XLSM_PATH}")
class Fase2RealImportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="importer", password="StrongPassword123!")

    def test_dry_run_and_real_import_idempotency_and_manual_protection(self):
        # 1. Dry-run não grava nada no banco
        preview = preview_v10_workbook(XLSM_PATH)
        self.assertTrue(preview["dry_run"])
        self.assertEqual(preview["summary"]["products_valid"], 224)
        self.assertEqual(preview["summary"]["products_conflicted"], 2)
        self.assertEqual(preview["summary"]["equipments_valid"], 61)
        self.assertEqual(Product.objects.count(), 0)
        self.assertEqual(ImportBatch.objects.count(), 0)

        # 2. Importação transacional real
        batch = import_v10_workbook(XLSM_PATH, user=self.user)
        self.assertEqual(batch.status, "completed")
        self.assertEqual(Product.objects.count(), 224)
        self.assertEqual(Equipment.objects.count(), 61)
        self.assertGreater(ScenarioEquipment.objects.count(), 0)

        # Separação master vs simulation_variant
        master_routes = ProductRoute.objects.filter(route_kind=ProductRoute.RouteKind.MASTER)
        variant_routes = ProductRoute.objects.filter(route_kind=ProductRoute.RouteKind.SIMULATION_VARIANT)
        self.assertGreater(master_routes.count(), 0)
        self.assertGreater(variant_routes.count(), 0)
        self.assertTrue(all(not r.is_operational_eligible for r in variant_routes))

        # Produtos específicos 942, 941, 1859
        for code in ("942", "941", "1859"):
            prod = Product.objects.get(official_code=code)
            self.assertGreater(prod.routes.count(), 0, f"Produto {code} deveria possuir rotas.")

        # Equipamentos alternativos por etapa em Tabela5 (multi-equipamento sem RouteStep.equipment arbitrário)
        multi_steps = [s for s in RouteStep.objects.all() if s.eligible_equipments.count() > 1]
        self.assertGreater(len(multi_steps), 0)
        self.assertIsNone(multi_steps[0].equipment)

        # Nomes divergentes mantidos pendentes em ImportIssue (sem auto-associação)
        unresolved = ImportIssue.objects.filter(
            batch=batch, code="EQUIPAMENTO_NAO_CADASTRADO",
            resolution_status=ImportIssue.ResolutionStatus.PENDING,
        )
        self.assertGreater(unresolved.count(), 0)

        # OEEs anômalos registrados (zero e above_100)
        self.assertGreater(OEERecord.objects.filter(validation_status="zero").count(), 0)
        self.assertGreater(ImportIssue.objects.filter(batch=batch, code="OEE_ABOVE_100").count(), 0)

        # 3. Proteção de alterações manuais + reimportação idempotente
        eq_sample = Equipment.objects.first()
        current_imp_oee = OEERecord.objects.filter(equipment=eq_sample, superseded_by__isnull=True).first()
        manual_oee = OEERecord.objects.create(
            equipment=eq_sample,
            value=Decimal("0.88000"),
            source=OEERecord.Source.MANUAL,
            supersedes=current_imp_oee,
            created_by=self.user,
            justification="Ajuste manual protegido",
        )
        prod_manual = Product.objects.create(
            official_code="MANUAL-001", name="Produto Manual", source="manual"
        )

        counts_before = {
            "products": Product.objects.count(),
            "equipments": Equipment.objects.count(),
            "routes": ProductRoute.objects.count(),
            "steps": RouteStep.objects.count(),
            "step_eqs": RouteStepEquipment.objects.count(),
            "oee": OEERecord.objects.count(),
        }

        batch2 = import_v10_workbook(XLSM_PATH, user=self.user)
        self.assertEqual(Product.objects.count(), counts_before["products"])
        self.assertEqual(Equipment.objects.count(), counts_before["equipments"])
        self.assertEqual(ProductRoute.objects.count(), counts_before["routes"])
        self.assertEqual(RouteStep.objects.count(), counts_before["steps"])
        self.assertEqual(RouteStepEquipment.objects.count(), counts_before["step_eqs"])
        self.assertEqual(OEERecord.objects.count(), counts_before["oee"])
        # OEE manual segue vigente
        manual_oee.refresh_from_db()
        self.assertTrue(manual_oee.is_current)
        self.assertEqual(Product.objects.get(official_code="MANUAL-001").name, "Produto Manual")
        self.assertGreater(
            ImportIssue.objects.filter(batch=batch2, code="OEE_MANUAL_PRESERVADO").count(), 0
        )

    def test_import_api_preview_confirm_and_issue_resolve(self):
        client = APIClient()
        client.force_authenticate(user=self.user)
        with open(XLSM_PATH, "rb") as fh:
            upload = SimpleUploadedFile("dezembro.xlsm", fh.read(), content_type="application/vnd.ms-excel.sheet.macroEnabled.12")
        res_prev = client.post("/api/imports/preview/", {"file": upload}, format="multipart")
        self.assertEqual(res_prev.status_code, 200)
        upload_id = res_prev.data["upload_id"]

        res_conf = client.post("/api/imports/confirm/", {"upload_id": upload_id, "filename": "dezembro.xlsm"}, format="json")
        self.assertEqual(res_conf.status_code, 201)
        batch_id = res_conf.data["id"]

        issue = ImportIssue.objects.filter(batch_id=batch_id, code="EQUIPAMENTO_NAO_CADASTRADO").first()
        self.assertIsNotNone(issue)
        target_eq = Equipment.objects.first()
        res_res = client.post(f"/api/import-issues/{issue.id}/resolve/", {"equipment_id": target_eq.id}, format="json")
        self.assertEqual(res_res.status_code, 200)
        self.assertTrue(EquipmentAlias.objects.filter(raw_name=issue.raw_identifier, equipment=target_eq).exists())
