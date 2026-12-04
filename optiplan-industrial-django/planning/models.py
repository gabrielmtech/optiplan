from django.db import models
from decimal import Decimal
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError

class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

class Product(TimestampedModel):
    project_code = models.CharField("Código do projeto", max_length=80, blank=True)
    code = models.CharField("Código", max_length=80, blank=True)
    official_code = models.CharField("Código oficial / PA", max_length=80, unique=True)
    name = models.CharField("Produto", max_length=255)
    family = models.CharField("Família", max_length=120, blank=True)
    sector = models.CharField("Setor", max_length=120, blank=True)
    has_route = models.BooleanField("Possui rota", default=True)
    active = models.BooleanField("Ativo", default=True)
    source = models.CharField(max_length=40, default="manual")
    class Meta:
        ordering = ["official_code"]
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
    def __str__(self):
        return f"{self.official_code} - {self.name}"

class Equipment(TimestampedModel):
    name = models.CharField("Equipamento", max_length=255, unique=True)
    site = models.CharField(max_length=100, blank=True)
    sector = models.CharField(max_length=120, blank=True)
    stage = models.CharField("Etapa padrão", max_length=120, blank=True)
    oee = models.DecimalField(max_digits=7, decimal_places=5, null=True, blank=True,
                              validators=[MinValueValidator(0), MaxValueValidator(1)])
    shift_regime = models.CharField(max_length=40, blank=True)
    setup_minutes = models.PositiveIntegerField(null=True, blank=True)
    initial_product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL,
                                        related_name="initial_equipment_states")
    active = models.BooleanField(default=True)
    source = models.CharField(max_length=40, default="manual")
    class Meta:
        ordering = ["name"]
        verbose_name = "Equipamento"
        verbose_name_plural = "Equipamentos"
    def __str__(self):
        return self.name

class OEERecord(TimestampedModel):
    class Source(models.TextChoices):
        COGTIVE = "cogtive", "COGTIVE"
        PLAN_2026 = "plan_2026", "Plano 2026"
        HISTORICAL = "historical", "Histórico"
        MANUAL = "manual", "Cadastro manual"
        IMPORT = "import", "Importação"
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="oee_records")
    value = models.DecimalField("OEE (0 a 1)", max_digits=7, decimal_places=5,
                                validators=[MinValueValidator(0), MaxValueValidator(1)])
    source = models.CharField("Origem", max_length=24, choices=Source.choices, default=Source.MANUAL)
    period = models.CharField("Período de referência", max_length=100, blank=True)
    shift = models.CharField("Turno", max_length=80, blank=True)
    reference_date = models.DateField("Data de referência", null=True, blank=True)
    notes = models.TextField(blank=True)
    imported_batch = models.ForeignKey("ImportBatch", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="oee_records")
    class Meta:
        ordering = ["equipment__name", "period", "shift", "-created_at"]
        verbose_name = "Registro de OEE"
        verbose_name_plural = "Registros de OEE"
        indexes = [models.Index(fields=["equipment", "source", "period", "shift"])]
    @property
    def value_percent(self):
        return self.value * 100

    def __str__(self):
        return f"{self.equipment.name} | {self.get_source_display()} | {self.value:.1%}"

class PlanningScenario(TimestampedModel):
    class OEEReference(models.TextChoices):
        COGTIVE = "cogtive", "OEE COGTIVE"
        PLAN_2026 = "plan_2026", "OEE Plano 2026"
        HISTORICAL = "historical", "OEE geral / histórico"
        MANUAL = "manual", "OEE cadastrado manualmente"
    name = models.CharField("Nome do cenário", max_length=160, unique=True)
    description = models.TextField(blank=True)
    oee_reference = models.CharField("Referência de OEE", max_length=24,
                                     choices=OEEReference.choices, default=OEEReference.COGTIVE)
    period = models.CharField("Período de planejamento", max_length=100, blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        verbose_name = "Cenário de planejamento"
        verbose_name_plural = "Cenários de planejamento"
    def __str__(self):
        return self.name

class ProductRoute(TimestampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="routes")
    name = models.CharField(max_length=160, default="Rota principal")
    source = models.CharField(max_length=40, default="manual")
    active = models.BooleanField(default=True)
    class Meta:
        unique_together = [("product", "name")]
        verbose_name = "Rota de produto"
        verbose_name_plural = "Rotas de produtos"
    def __str__(self):
        return f"{self.product.official_code} - {self.name}"

class RouteStep(TimestampedModel):
    route = models.ForeignKey(ProductRoute, on_delete=models.CASCADE, related_name="steps")
    sequence = models.PositiveIntegerField()
    stage = models.CharField("Etapa", max_length=160)
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT, related_name="route_steps")
    speed_units_hour = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    standard_batch = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    utilization = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    source_row = models.PositiveIntegerField(null=True, blank=True)
    class Meta:
        ordering = ["route", "sequence", "id"]
        constraints = [models.UniqueConstraint(fields=["route", "sequence", "equipment"], name="uniq_route_step_equipment")]
        verbose_name = "Etapa da rota"
        verbose_name_plural = "Etapas das rotas"
    def __str__(self):
        return f"{self.route} | {self.sequence} - {self.stage} - {self.equipment}"

class EquipmentFlow(TimestampedModel):
    class DependencyType(models.TextChoices):
        DIRECT = "direct", "Dependência direta"
        BUFFER = "buffer", "Com estoque intermediário"
        ALTERNATIVE = "alternative", "Fonte alternativa"
    upstream = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="outgoing_flows")
    downstream = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="incoming_flows")
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.CASCADE)
    dependency_type = models.CharField(max_length=20, choices=DependencyType.choices, default=DependencyType.DIRECT)
    buffer_capacity = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    transfer_rate_per_hour = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    notes = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["upstream", "downstream", "product"], name="uniq_equipment_flow_product")]
        verbose_name = "Ligação de fluxo"
        verbose_name_plural = "Ligações de fluxo"

class ProductionLine(TimestampedModel):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    equipment = models.ManyToManyField(Equipment, related_name="production_lines", blank=True)
    class Meta:
        verbose_name = "Linha de produção"
        verbose_name_plural = "Linhas de produção"
    def __str__(self):
        return self.name

class PlannedDowntime(TimestampedModel):
    class Scope(models.TextChoices):
        EQUIPMENT = "equipment", "Equipamento"
        LINE = "line", "Linha"
        MULTIPLE = "multiple", "Múltiplos recursos"
    title = models.CharField(max_length=180)
    reason = models.CharField(max_length=180, blank=True)
    scope = models.CharField(max_length=20, choices=Scope.choices, default=Scope.EQUIPMENT)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    equipment = models.ManyToManyField(Equipment, blank=True, related_name="downtimes")
    lines = models.ManyToManyField(ProductionLine, blank=True, related_name="downtimes")
    original_text = models.TextField(blank=True)
    interpretation_status = models.CharField(max_length=30, default="manual")
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["start_at"]
        verbose_name = "Parada programada"
        verbose_name_plural = "Paradas programadas"
    def clean(self):
        if self.end_at <= self.start_at:
            raise ValidationError("O fim da parada deve ser posterior ao início.")
    def __str__(self):
        return self.title

class EquipmentShift(TimestampedModel):
    class Regime(models.TextChoices):
        SHIFT_1 = "shift_1", "Turno 1"
        SHIFT_2 = "shift_2", "Turno 2"
        SHIFT_3 = "shift_3", "Turno 3"
        ADMIN = "admin", "ADM"
        TWELVE_36 = "12x36", "12x36"
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="shifts")
    regime = models.CharField(max_length=20, choices=Regime.choices)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    anchor_date = models.DateField(null=True, blank=True)
    works_on_anchor = models.BooleanField(default=True)
    weekdays = models.JSONField(default=list, blank=True)
    class Meta:
        verbose_name = "Jornada do equipamento"
        verbose_name_plural = "Jornadas dos equipamentos"

class Holiday(TimestampedModel):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=160)
    affects_regular_shifts = models.BooleanField(default=True)
    affects_12x36 = models.BooleanField(default=False)
    class Meta:
        ordering = ["date"]
        verbose_name = "Feriado"
        verbose_name_plural = "Feriados"

class ImportBatch(TimestampedModel):
    filename = models.CharField(max_length=255)
    status = models.CharField(max_length=30, default="completed")
    products_created = models.PositiveIntegerField(default=0)
    products_updated = models.PositiveIntegerField(default=0)
    equipment_created = models.PositiveIntegerField(default=0)
    routes_created = models.PositiveIntegerField(default=0)
    route_steps_created = models.PositiveIntegerField(default=0)
    oee_created = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Lote de importação"
        verbose_name_plural = "Lotes de importação"



class ProductDemand(TimestampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="demands")
    period_start = models.DateField()
    period_end = models.DateField()
    quantity = models.DecimalField(max_digits=16, decimal_places=3, validators=[MinValueValidator(0)])
    priority = models.PositiveIntegerField(default=100, help_text="Menor número = maior prioridade")
    source = models.CharField(max_length=40, default="manual")
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["priority", "period_start"]
        constraints = [models.CheckConstraint(condition=models.Q(period_end__gte=models.F("period_start")), name="demand_period_valid")]
        verbose_name = "Demanda de produto"
        verbose_name_plural = "Demandas de produtos"

class InventoryItem(TimestampedModel):
    class Kind(models.TextChoices):
        FINISHED = "finished", "Produto acabado"
        SEMI = "semi", "Semiacabado"
        RAW = "raw", "Matéria-prima"
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.CASCADE, related_name="inventory")
    code = models.CharField(max_length=100, blank=True)
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    quantity = models.DecimalField(max_digits=16, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    unit = models.CharField(max_length=30, default="un")
    location = models.CharField(max_length=120, blank=True)
    as_of = models.DateField()
    class Meta:
        ordering = ["name"]
        verbose_name = "Estoque"
        verbose_name_plural = "Estoques"

class PurchaseOrder(TimestampedModel):
    code = models.CharField(max_length=100, unique=True)
    item_code = models.CharField(max_length=100)
    item_name = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=16, decimal_places=3, validators=[MinValueValidator(0)])
    expected_date = models.DateField()
    status = models.CharField(max_length=30, default="planned")
    supplier = models.CharField(max_length=180, blank=True)
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["expected_date"]
        verbose_name = "Compra prevista"
        verbose_name_plural = "Compras previstas"

class EquipmentSetup(TimestampedModel):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="setup_rules")
    from_product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL, related_name="setup_from_rules")
    to_product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.CASCADE, related_name="setup_to_rules")
    duration_minutes = models.PositiveIntegerField(validators=[MinValueValidator(0)])
    notes = models.TextField(blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["equipment", "from_product", "to_product"], name="uniq_equipment_setup_transition")]
        verbose_name = "Regra de setup"
        verbose_name_plural = "Regras de setup"

class CapacityOverride(TimestampedModel):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="capacity_overrides")
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    available_hours = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])
    reason = models.CharField(max_length=180, blank=True)
    class Meta:
        ordering = ["period_start"]
        verbose_name = "Capacidade disponível"
        verbose_name_plural = "Capacidades disponíveis"

class OptimizationRun(TimestampedModel):
    class Engine(models.TextChoices):
        HEURISTIC = "heuristic", "Heurístico"
        CPSAT = "cp_sat", "OR-Tools CP-SAT"
    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        RUNNING = "running", "Executando"
        COMPLETED = "completed", "Concluído"
        PARTIAL = "partial", "Parcial"
        FAILED = "failed", "Falhou"
    scenario = models.ForeignKey(PlanningScenario, on_delete=models.PROTECT, related_name="optimization_runs")
    engine = models.CharField(max_length=20, choices=Engine.choices, default=Engine.HEURISTIC)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    objective = models.CharField(max_length=30, default="demand")
    period_start = models.DateField()
    period_end = models.DateField()
    available_hours = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("160"))
    result = models.JSONField(default=dict, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True)
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Execução de otimização"
        verbose_name_plural = "Execuções de otimização"

class OptimizationAllocation(TimestampedModel):
    run = models.ForeignKey(OptimizationRun, on_delete=models.CASCADE, related_name="allocations")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    route_step = models.ForeignKey(RouteStep, null=True, blank=True, on_delete=models.SET_NULL)
    equipment = models.ForeignKey(Equipment, null=True, blank=True, on_delete=models.SET_NULL)
    planned_quantity = models.DecimalField(max_digits=16, decimal_places=3, default=0)
    required_hours = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    sequence = models.PositiveIntegerField(default=1)
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["sequence", "product__official_code"]
        verbose_name = "Alocação otimizada"
        verbose_name_plural = "Alocações otimizadas"
