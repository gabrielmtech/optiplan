import { api } from "./client";
import type {
  Equipment, ImportBatch, ImportIssue, ImportPreview, ListParams, OEERecord, OptimizationRun,
  Overview, Paginated, PlanningScenario, Product, ProductRoute, ScenarioEquipment,
  ScenarioRouteSelection, User,
} from "./types";

/** Funções tipadas por recurso. Nenhuma regra de negócio vive aqui: o backend calcula, o frontend exibe. */
export const authApi = {
  csrf: () => api.get<{ detail: string }>("/api/auth/csrf/"),
  login: (username: string, password: string) => api.post<User>("/api/auth/login/", { username, password }),
  logout: () => api.post<void>("/api/auth/logout/"),
  me: (signal?: AbortSignal) => api.get<User>("/api/auth/me/", undefined, signal),
};

export const overviewApi = {
  get: (signal?: AbortSignal) => api.get<Overview>("/api/overview/", undefined, signal),
};

export const productsApi = {
  list: (params?: ListParams, signal?: AbortSignal) => api.get<Paginated<Product>>("/api/products/", params, signal),
};

export const equipmentApi = {
  list: (params?: ListParams, signal?: AbortSignal) => api.get<Paginated<Equipment>>("/api/equipment/", params, signal),
};

export const scenariosApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<PlanningScenario>>("/api/scenarios/", params, signal),
  create: (body: Partial<PlanningScenario>) =>
    api.post<PlanningScenario>("/api/scenarios/", body),
};

export const scenarioEquipmentsApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<ScenarioEquipment>>("/api/scenario-equipments/", params, signal),
  create: (body: { scenario: number; equipment: number; selected: boolean }) =>
    api.post<ScenarioEquipment>("/api/scenario-equipments/", body),
  patch: (id: number, body: { selected: boolean }) =>
    api.patch<ScenarioEquipment>(`/api/scenario-equipments/${id}/`, body),
};

export const scenarioRoutesApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<ScenarioRouteSelection>>("/api/scenario-routes/", params, signal),
  create: (body: { scenario: number; route: number; selected: boolean }) =>
    api.post<ScenarioRouteSelection>("/api/scenario-routes/", body),
  patch: (id: number, body: { selected: boolean }) =>
    api.patch<ScenarioRouteSelection>(`/api/scenario-routes/${id}/`, body),
};

export const routesApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<ProductRoute>>("/api/routes/", params, signal),
};

export const oeeApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<OEERecord>>("/api/oee/", params, signal),
  create: (body: {
    equipment: number;
    value: string;
    source: string;
    period?: string;
    shift?: string;
    supersedes?: number | null;
    justification: string;
  }) => api.post<OEERecord>("/api/oee/", body),
};

export const importsApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<ImportBatch>>("/api/imports/", params, signal),
  preview: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.postForm<ImportPreview>("/api/imports/preview/", fd);
  },
  confirm: (body: { upload_id: string; filename?: string; scenario_id?: number }) =>
    api.post<ImportBatch>("/api/imports/confirm/", body),
};

export const importIssuesApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<ImportIssue>>("/api/import-issues/", params, signal),
  resolve: (id: number, body: { equipment_id?: number; resolution_status?: string }) =>
    api.post<ImportIssue>(`/api/import-issues/${id}/resolve/`, body),
};

export const optimizationRunsApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<OptimizationRun>>("/api/optimization-runs/", params, signal),
  create: (body: {
    scenario: number;
    engine: string;
    objective: string;
    period_start: string;
    period_end: string;
    available_hours: string;
  }) => api.post<OptimizationRun>("/api/optimization-runs/", body),
  execute: (id: number, body: { mode: string; objective: string; solver: string }) =>
    api.post<OptimizationRun>(`/api/optimization-runs/${id}/execute/`, body),
};
