import { ApiError, api, buildQuery, getCookie, setUnauthorizedHandler } from "./client";
import { jsonResponse, mockFetch } from "../test/helpers";

describe("buildQuery", () => {
  it("ignora valores vazios e codifica os demais", () => {
    expect(buildQuery({ page: 2, search: "", page_size: 10, ordering: undefined })).toBe("?page=2&page_size=10");
    expect(buildQuery({ search: "ação" })).toBe("?search=a%C3%A7%C3%A3o");
    expect(buildQuery(undefined)).toBe("");
  });
});

describe("api client", () => {
  it("GET envia cookies de sessão e não envia CSRF", async () => {
    const { calls } = mockFetch({ "GET /api/products/": jsonResponse({ count: 0, next: null, previous: null, results: [] }) });
    await api.get("/api/products/", { page: 1 });
    expect(calls[0].url).toBe("/api/products/?page=1");
    expect(calls[0].init?.credentials).toBe("same-origin");
    expect((calls[0].init?.headers as Record<string, string>)["X-CSRFToken"]).toBeUndefined();
  });

  it("POST usa o token CSRF do cookie e envia JSON", async () => {
    document.cookie = "csrftoken=abc123; path=/";
    const { calls } = mockFetch({ "POST /api/auth/login/": jsonResponse({ ok: true }) });
    await api.post("/api/auth/login/", { username: "a", password: "b" });
    const headers = calls[0].init?.headers as Record<string, string>;
    expect(headers["X-CSRFToken"]).toBe("abc123");
    expect(headers["Content-Type"]).toBe("application/json");
    expect(calls[0].init?.body).toBe(JSON.stringify({ username: "a", password: "b" }));
  });

  it("busca o cookie CSRF quando ele ainda não existe", async () => {
    const { calls } = mockFetch({
      "GET /api/auth/csrf/": () => {
        document.cookie = "csrftoken=novo; path=/";
        return jsonResponse({ detail: "ok" });
      },
      "POST /api/auth/logout/": jsonResponse(null, 204),
    });
    await api.post("/api/auth/logout/");
    expect(calls.map((c) => c.url)).toEqual(["/api/auth/csrf/", "/api/auth/logout/"]);
    expect((calls[1].init?.headers as Record<string, string>)["X-CSRFToken"]).toBe("novo");
  });

  it("devolve undefined em respostas 204", async () => {
    document.cookie = "csrftoken=x; path=/";
    mockFetch({ "POST /api/auth/logout/": jsonResponse(null, 204) });
    await expect(api.post("/api/auth/logout/")).resolves.toBeUndefined();
  });

  it("lança ApiError com status e mensagem do servidor", async () => {
    mockFetch({ "GET /api/x/": jsonResponse({ detail: "Algo inválido." }, 400) });
    const error = await api.get("/api/x/").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(400);
    expect((error as ApiError).message).toBe("Algo inválido.");
  });

  it("usa mensagens padrão quando o corpo não traz detalhe", async () => {
    mockFetch({ "GET /a/": new Response("erro", { status: 500 }), "GET /b/": jsonResponse({}, 403), "GET /c/": jsonResponse({}, 429) });
    expect(((await api.get("/a/").catch((e) => e)) as ApiError).message).toMatch(/servidor/i);
    expect(((await api.get("/b/").catch((e) => e)) as ApiError).message).toMatch(/permissão/i);
    expect(((await api.get("/c/").catch((e) => e)) as ApiError).message).toMatch(/tentativas/i);
  });

  it("aciona o tratador de sessão expirada em 401", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    mockFetch({ "GET /api/products/": jsonResponse({ detail: "x" }, 401) });
    await expect(api.get("/api/products/")).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledOnce();
    setUnauthorizedHandler(null);
  });

  it("getCookie lê valores e devolve null quando ausente", () => {
    document.cookie = "teste=valor%20x; path=/";
    expect(getCookie("teste")).toBe("valor x");
    expect(getCookie("inexistente")).toBeNull();
  });
});
