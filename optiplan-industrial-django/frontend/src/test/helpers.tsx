import { vi } from "vitest";

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

type Handler = (url: string, init?: RequestInit) => Response | Promise<Response>;

/** Substitui fetch por um roteador simples "METHOD /caminho" -> resposta. Registra as chamadas. */
export function mockFetch(routes: Record<string, Handler | Response>) {
  const calls: { url: string; init?: RequestInit }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, init });
    const method = (init?.method ?? "GET").toUpperCase();
    const key = `${method} ${url.split("?")[0]}`;
    const route = routes[key];
    if (!route) return jsonResponse({ detail: `rota não mockada: ${key}` }, 404);
    return typeof route === "function" ? route(url, init) : route.clone();
  });
  vi.stubGlobal("fetch", fn);
  return { calls, fn };
}

export const USER = {
  id: 1, username: "ana", first_name: "Ana", last_name: "Silva", email: "ana@example.com",
  is_staff: false, is_superuser: false, groups: [],
};
