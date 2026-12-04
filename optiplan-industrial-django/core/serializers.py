import copy

from django.core.exceptions import FieldDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class ModelCleanMixin:
    """Executa o ``Model.clean()`` durante a validação do serializer.

    O DRF não chama ``clean()`` dos modelos; sem isto, regras definidas no modelo (por exemplo,
    "fim da parada posterior ao início") valem no Admin, mas não na API. Campos many-to-many são
    ignorados, pois não podem ser atribuídos a uma instância ainda não salva.
    """

    def validate(self, attrs):
        attrs = super().validate(attrs)
        model = self.Meta.model
        candidate = copy.copy(self.instance) if self.instance is not None else model()
        for name, value in attrs.items():
            try:
                field = model._meta.get_field(name)
            except FieldDoesNotExist:
                continue
            if field.many_to_many or field.one_to_many:
                continue
            setattr(candidate, name, value)
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "error_dict") else exc.messages
            raise serializers.ValidationError(detail)
        return attrs


class CleanedModelSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """ModelSerializer que respeita as regras de ``clean()`` do modelo."""


# --- Serializers apenas de resposta (documentação OpenAPI e contrato com o frontend) -----------------------
class OverviewCountsSerializer(serializers.Serializer):
    products_active = serializers.IntegerField()
    equipment_active = serializers.IntegerField()
    routes_active = serializers.IntegerField()
    route_steps = serializers.IntegerField()
    oee_records = serializers.IntegerField()
    scenarios = serializers.IntegerField()
    demands = serializers.IntegerField()
    inventory_items = serializers.IntegerField()
    purchase_orders = serializers.IntegerField()
    optimization_runs = serializers.IntegerField()


class FamilyCountSerializer(serializers.Serializer):
    family = serializers.CharField()
    count = serializers.IntegerField()


class DataGapsSerializer(serializers.Serializer):
    active_equipment_without_oee = serializers.IntegerField()
    active_products_without_active_route = serializers.IntegerField()


class OverviewSerializer(serializers.Serializer):
    counts = OverviewCountsSerializer()
    products_by_family = FamilyCountSerializer(many=True)
    runs_by_status = serializers.DictField(child=serializers.IntegerField())
    oee_records_by_source = serializers.DictField(child=serializers.IntegerField())
    data_gaps = DataGapsSerializer()
    notes = serializers.ListField(child=serializers.CharField())


class CsrfResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    csrfToken = serializers.CharField()
