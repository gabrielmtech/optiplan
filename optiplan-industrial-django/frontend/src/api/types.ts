/** Tipos que espelham as respostas da API do OptiPlan (Django REST Framework). Decimais chegam como string. */

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ListParams {
  page?: number;
  page_size?: number;
  search?: string;
  ordering?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface User {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  is_staff: boolean;
  is_superuser: boolean;
  groups: string[];
}

export interface Product {
  id: number;
  project_code: string;
  code: string;
  official_code: string;
  name: string;
  family: string;
  sector: string;
  has_route: boolean;
  active: boolean;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface Equipment {
  id: number;
  name: string;
  tag: string;
  site: string;
  sector: string;
  stage: string;
  oee: string | null;
  shift_regime: string;
  setup_minutes: number | null;
  active: boolean;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface RouteStepEquipment {
  id: number;
  step: number;
  equipment: number;
  equipment_name: string;
  equipment_tag: string;
  role: "official" | "alternative" | "unknown";
  is_official: boolean;
  speed_units_hour: string | null;
  standard_batch: string | null;
  utilization: string | null;
  route_index: string;
  rota_considerada: string;
  status_rota: string;
  rota_oficial: string;
  ref_considerar_rota: string;
  considera_na_meta_pcp: string;
  source_row: number | null;
  active: boolean;
}

export interface RouteStep {
  id: number;
  route: number;
  sequence: number;
  stage: string;
  equipment: number | null;
  equipment_name: string | null;
  eligible_equipments: RouteStepEquipment[];
  source_row: number | null;
}

export interface ProductRoute {
  id: number;
  product: number;
  product_code: string;
  product_name: string;
  name: string;
  route_kind: "master" | "simulation_variant";
  route_index: string;
  is_operational_eligible: boolean;
  source: string;
  source_sheet: string;
  rota_considerada: string;
  status_rota: string;
  rota_oficial: string;
  ref_considerar_rota: string;
  considera_na_meta_pcp: string;
  active: boolean;
  steps: RouteStep[];
}

export interface OEERecord {
  id: number;
  equipment: number;
  equipment_name: string;
  value: string;
  source: string;
  period: string;
  shift: string;
  reference_date: string | null;
  notes: string;
  validation_status: string;
  supersedes: number | null;
  created_by: number | null;
  created_by_username: string | null;
  justification: string;
  is_current: boolean;
  created_at: string;
}

export interface ImportIssue {
  id: number;
  batch: number;
  severity: "error" | "warning" | "info";
  code: string;
  sheet_name: string;
  source_row: number | null;
  entity_type: string;
  raw_identifier: string;
  message: string;
  resolution_status: "pending" | "resolved" | "ignored";
  created_at: string;
}

export interface ImportBatch {
  id: number;
  filename: string;
  sha256: string;
  status: string;
  dry_run: boolean;
  products_created: number;
  products_updated: number;
  equipment_created: number;
  routes_created: number;
  route_steps_created: number;
  oee_created: number;
  issues_count: number;
  summary: Record<string, unknown>;
  reconciliation: Record<string, unknown>;
  created_at: string;
}

export interface ImportPreview {
  dry_run: boolean;
  upload_id: string;
  filename: string;
  summary: {
    filename: string;
    products_valid: number;
    products_conflicted: number;
    products_ignored: number;
    equipments_valid: number;
    scenario_equipments: number;
    master_step_rows: number;
    variant_step_rows: number;
    unresolved_equipments: string[];
    issues_count: number;
  };
  issues: { severity: string; code: string; sheet_name: string; source_row: number | null; raw_identifier: string; message: string }[];
  unresolved_equipments: string[];
}

export interface PlanningScenario {
  id: number;
  name: string;
  description?: string;
  oee_reference: string;
  route_selection_mode: string;
  period: string;
  active: boolean;
}

export interface ScenarioEquipment {
  id: number;
  scenario: number;
  equipment: number;
  equipment_name: string;
  equipment_tag: string;
  selected: boolean;
  source: string;
}

export interface ScenarioRouteSelection {
  id: number;
  scenario: number;
  route: number;
  route_name: string;
  route_kind: string;
  product_code: string;
  selected: boolean;
}

export type RunStatus = "pending" | "running" | "completed" | "partial" | "failed";

export interface OptimizationAllocation {
  id: number;
  product: number;
  product_code: string;
  route_step: number | null;
  equipment: number | null;
  equipment_name: string;
  planned_quantity: string;
  required_hours: string;
  sequence: number;
  notes: string;
}

export interface OptimizationRunResult {
  engine_version?: string;
  input_fingerprint?: string;
  mode?: string;
  objective?: string;
  total_demand?: string;
  planned_quantity?: string;
  unmet_quantity?: string;
  method?: string;
  totals?: {
    demanda_caixas?: number;
    volume_planejado_caixas?: number;
    cobertura?: number | null;
    unidades?: number;
    lotes?: number;
  };
  plan?: { produto: string; rota: number; lotes: number; volume_caixas: number; equipamentos: string[] }[];
  equipment_load?: { equipamento: string; carga_h: number; capacidade_h: number; utilizacao: number | null }[];
  demand_coverage?: { produto: string; demanda_referencia_caixas: number; volume_planejado_caixas: number; nao_atendida_caixas: number }[];
  [key: string]: unknown;
}

export interface OptimizationRun {
  id: number;
  scenario: number;
  engine: string;
  status: RunStatus;
  objective: string;
  period_start: string;
  period_end: string;
  available_hours: string;
  result: OptimizationRunResult;
  allocations?: OptimizationAllocation[];
  warnings: unknown[];
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface Overview {
  counts: {
    products_active: number;
    equipment_active: number;
    routes_active: number;
    route_steps: number;
    oee_records: number;
    scenarios: number;
    demands: number;
    inventory_items: number;
    purchase_orders: number;
    optimization_runs: number;
  };
  products_by_family: { family: string; count: number }[];
  runs_by_status: Record<string, number>;
  oee_records_by_source: Record<string, number>;
  data_gaps: {
    active_equipment_without_oee: number;
    active_products_without_active_route: number;
  };
  notes: string[];
}
