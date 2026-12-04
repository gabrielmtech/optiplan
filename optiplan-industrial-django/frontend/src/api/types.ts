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

export interface PlanningScenario {
  id: number;
  name: string;
  oee_reference: string;
  period: string;
  active: boolean;
}

export type RunStatus = "pending" | "running" | "completed" | "partial" | "failed";

export interface OptimizationRunResult {
  total_demand?: string;
  planned_quantity?: string;
  unmet_quantity?: string;
  method?: string;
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
