import { api } from "./client";
import type {
  Equipment, ListParams, OptimizationRun, Overview, Paginated, PlanningScenario, Product, User,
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
};

export const optimizationRunsApi = {
  list: (params?: ListParams, signal?: AbortSignal) =>
    api.get<Paginated<OptimizationRun>>("/api/optimization-runs/", params, signal),
};
