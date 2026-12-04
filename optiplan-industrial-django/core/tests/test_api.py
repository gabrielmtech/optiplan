import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from planning.models import (Equipment, OEERecord, OptimizationRun, PlanningScenario, Product, ProductDemand,
                             ProductRoute, RouteStep)

User = get_user_model()


class AuthenticatedTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user("tester", password="Senha-Forte-123"))


class PreservedEndpointsTests(AuthenticatedTestCase):
    def test_every_existing_endpoint_still_answers(self):
        for name in ["products", "equipment", "routes", "flows", "downtimes", "oee", "scenarios", "demand",
                     "inventory", "purchases", "setups", "capacity-overrides", "optimization-runs"]:
            with self.subTest(endpoint=name):
                self.assertEqual(self.client.get(f"/api/{name}/").status_code, 200)

    def test_crud_still_works(self):
        created = self.client.post("/api/products/", {"official_code": "P-1", "name": "Prod", "family": "F"}, format="json")
        self.assertEqual(created.status_code, 201)
        pk = created.json()["id"]
        self.assertEqual(self.client.patch(f"/api/products/{pk}/", {"name": "Novo"}, format="json").status_code, 200)
        self.assertEqual(self.client.get(f"/api/products/?search=Novo").json()["count"], 1)
        self.assertEqual(self.client.get("/api/products/?family=F").json()["count"], 1)
        self.assertEqual(self.client.delete(f"/api/products/{pk}/").status_code, 204)

    def test_execute_endpoint_still_runs_engine(self):
        scenario = PlanningScenario.objects.create(name="Cenário", oee_reference="manual")
        run = OptimizationRun.objects.create(scenario=scenario, period_start=date(2026, 12, 1),
                                             period_end=date(2026, 12, 31))
        response = self.client.post(f"/api/optimization-runs/{run.pk}/execute/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json()["status"], {"completed", "partial"})


class PaginationTests(AuthenticatedTestCase):
    def setUp(self):
        super().setUp()
        Product.objects.bulk_create([Product(official_code=f"P-{i:03d}", name=f"Produto {i}") for i in range(60)])

    def test_default_page_size_is_50(self):
        body = self.client.get("/api/products/").json()
        self.assertEqual(body["count"], 60)
        self.assertEqual(len(body["results"]), 50)
        self.assertIsNotNone(body["next"])

    def test_page_size_param_and_cap(self):
        self.assertEqual(len(self.client.get("/api/products/?page_size=10").json()["results"]), 10)
        self.assertEqual(len(self.client.get("/api/products/?page_size=9999").json()["results"]), 60)  # teto 200 > 60

    def test_second_page(self):
        body = self.client.get("/api/products/?page=2").json()
        self.assertEqual(len(body["results"]), 10)
        self.assertIsNone(body["next"])


class ModelCleanInApiTests(AuthenticatedTestCase):
    payload = {"title": "Parada", "scope": "equipment", "start_at": "2026-12-01T08:00:00Z", "end_at": "2026-12-01T12:00:00Z"}

    def test_valid_downtime_is_accepted(self):
        self.assertEqual(self.client.post("/api/downtimes/", self.payload, format="json").status_code, 201)

    def test_end_before_start_is_rejected_by_api(self):
        bad = {**self.payload, "end_at": "2026-12-01T06:00:00Z"}
        response = self.client.post("/api/downtimes/", bad, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("posterior", json.dumps(response.json()))

    def test_partial_update_that_breaks_rule_is_rejected(self):
        pk = self.client.post("/api/downtimes/", self.payload, format="json").json()["id"]
        response = self.client.patch(f"/api/downtimes/{pk}/", {"end_at": "2026-12-01T01:00:00Z"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_partial_update_that_keeps_rule_is_accepted(self):
        pk = self.client.post("/api/downtimes/", self.payload, format="json").json()["id"]
        response = self.client.patch(f"/api/downtimes/{pk}/", {"title": "Renomeada"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_many_to_many_fields_still_work(self):
        equipment = Equipment.objects.create(name="EQ-M2M")
        response = self.client.post("/api/downtimes/", {**self.payload, "equipment": [equipment.pk]}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["equipment"], [equipment.pk])


class OverviewTests(AuthenticatedTestCase):
    def test_empty_database_returns_zeros_and_no_invented_data(self):
        body = self.client.get("/api/overview/").json()
        self.assertTrue(all(v == 0 for v in body["counts"].values()))
        self.assertEqual(body["products_by_family"], [])
        self.assertEqual(body["runs_by_status"], {})
        self.assertEqual(body["data_gaps"], {"active_equipment_without_oee": 0, "active_products_without_active_route": 0})

    def test_counts_reflect_real_data(self):
        p1 = Product.objects.create(official_code="A", name="A", family="Líquidos")
        Product.objects.create(official_code="B", name="B", family="Líquidos")
        Product.objects.create(official_code="C", name="C")
        Product.objects.create(official_code="D", name="D", family="Sólidos", active=False)
        e1 = Equipment.objects.create(name="E1")
        Equipment.objects.create(name="E2")
        route = ProductRoute.objects.create(product=p1)
        RouteStep.objects.create(route=route, sequence=1, stage="Envase", equipment=e1, speed_units_hour=Decimal("100"))
        OEERecord.objects.create(equipment=e1, value=Decimal("0.7"), source="manual")
        ProductDemand.objects.create(product=p1, period_start=date(2026, 12, 1), period_end=date(2026, 12, 31),
                                     quantity=Decimal("10"), priority=1)
        scenario = PlanningScenario.objects.create(name="S", oee_reference="manual")
        OptimizationRun.objects.create(scenario=scenario, period_start=date(2026, 12, 1), period_end=date(2026, 12, 31))
        body = self.client.get("/api/overview/").json()
        c = body["counts"]
        self.assertEqual((c["products_active"], c["equipment_active"], c["routes_active"], c["route_steps"]), (3, 2, 1, 1))
        self.assertEqual((c["oee_records"], c["demands"], c["scenarios"], c["optimization_runs"]), (1, 1, 1, 1))
        self.assertEqual(body["products_by_family"], [{"family": "Líquidos", "count": 2}, {"family": "(sem família)", "count": 1}])
        self.assertEqual(body["runs_by_status"], {"pending": 1})
        self.assertEqual(body["oee_records_by_source"], {"manual": 1})
        self.assertEqual(body["data_gaps"], {"active_equipment_without_oee": 1, "active_products_without_active_route": 2})


class OpenApiTests(AuthenticatedTestCase):
    def test_schema_and_docs_available_to_authenticated_users(self):
        schema = self.client.get("/api/schema/?format=json")
        self.assertEqual(schema.status_code, 200)
        paths = schema.json()["paths"]
        for expected in ["/api/products/", "/api/overview/", "/api/auth/login/", "/api/optimization-runs/{id}/execute/"]:
            self.assertIn(expected, paths)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
