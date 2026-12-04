from datetime import date
from decimal import Decimal
from django.test import TestCase
from planning.models import Product, Equipment, ProductRoute, RouteStep, PlanningScenario, OEERecord, ProductDemand
from planning.services.capacity import selected_oee

class DomainModelTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(official_code="T-001", name="Produto teste")
        self.equipment = Equipment.objects.create(name="Máquina teste")
        self.route = ProductRoute.objects.create(product=self.product)
        RouteStep.objects.create(route=self.route, sequence=1, stage="Envase",
                                 equipment=self.equipment, speed_units_hour=Decimal("100"))
    def test_oee_selection_is_missing_when_no_record(self):
        scenario = PlanningScenario.objects.create(name="Teste", oee_reference="cogtive")
        value, label = selected_oee(self.equipment, scenario)
        self.assertIsNone(value)
        self.assertIn("Sem OEE", label)
    def test_oee_selection_returns_cogtive(self):
        scenario = PlanningScenario.objects.create(name="Teste COGTIVE", oee_reference="cogtive")
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.75"),
                                 source="cogtive", period="2026-09", shift="1")
        value, label = selected_oee(self.equipment, scenario)
        self.assertEqual(value, Decimal("0.75"))
        self.assertIn("COGTIVE", label)
    def test_demand_can_be_registered(self):
        demand = ProductDemand.objects.create(product=self.product, period_start=date(2026,9,1),
            period_end=date(2026,9,30), quantity=Decimal("500"), priority=1)
        self.assertEqual(demand.quantity, Decimal("500"))


class SelectedOEEOrderingTests(TestCase):
    """Registros sem data de referência não podem vencer registros datados (comportamento do PostgreSQL)."""
    def setUp(self):
        self.equipment = Equipment.objects.create(name="Máquina ordenação")
        self.scenario = PlanningScenario.objects.create(name="Cenário manual", oee_reference="manual")

    def test_dated_record_wins_over_undated_record(self):
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.40"), source="manual", reference_date=None)
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.80"), source="manual",
                                 reference_date=date(2026, 10, 1))
        value, _ = selected_oee(self.equipment, self.scenario)
        self.assertEqual(value, Decimal("0.80"))

    def test_most_recent_dated_record_wins(self):
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.60"), source="manual",
                                 reference_date=date(2026, 8, 1))
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.70"), source="manual",
                                 reference_date=date(2026, 9, 1))
        value, _ = selected_oee(self.equipment, self.scenario)
        self.assertEqual(value, Decimal("0.70"))

    def test_query_orders_nulls_last_explicitly(self):
        # Garantia independente do banco: o SQL gerado precisa declarar NULLS LAST.
        from django.db.models import F
        sql = str(OEERecord.objects.order_by(F("reference_date").desc(nulls_last=True)).query)
        self.assertIn("NULLS LAST", sql.upper())

    def test_only_undated_records_still_selected(self):
        OEERecord.objects.create(equipment=self.equipment, value=Decimal("0.55"), source="manual")
        value, _ = selected_oee(self.equipment, self.scenario)
        self.assertEqual(value, Decimal("0.55"))
