import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { App } from "../App";
import { jsonResponse, mockFetch, USER } from "../test/helpers";
import { AuthProvider } from "./AuthContext";

function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider><App /></AuthProvider>
    </MemoryRouter>,
  );
}

const emptyList = jsonResponse({ count: 0, next: null, previous: null, results: [] });

describe("autenticação", () => {
  it("sem sessão, rota interna redireciona para o login", async () => {
    mockFetch({ "GET /api/auth/me/": jsonResponse({ detail: "x" }, 401) });
    renderApp("/cadastros");
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
  });

  it("login com sucesso leva à visão geral e mostra o usuário", async () => {
    document.cookie = "csrftoken=tok; path=/";
    const { calls } = mockFetch({
      "GET /api/auth/me/": jsonResponse({ detail: "x" }, 401),
      "POST /api/auth/login/": jsonResponse(USER),
      "GET /api/overview/": jsonResponse({
        counts: { products_active: 3, equipment_active: 2, routes_active: 1, route_steps: 4, oee_records: 5, scenarios: 1, demands: 2, inventory_items: 0, purchase_orders: 0, optimization_runs: 0 },
        products_by_family: [], runs_by_status: {}, oee_records_by_source: {},
        data_gaps: { active_equipment_without_oee: 1, active_products_without_active_route: 0 }, notes: ["a", "b"],
      }),
    });
    renderApp("/");
    await userEvent.type(await screen.findByLabelText("Usuário"), "ana");
    await userEvent.type(screen.getByLabelText("Senha"), "segredo-123");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("heading", { name: "Visão geral" })).toBeInTheDocument();
    expect(screen.getByText("Ana Silva")).toBeInTheDocument();
    const login = calls.find((c) => c.url === "/api/auth/login/")!;
    expect(JSON.parse(String(login.init?.body))).toEqual({ username: "ana", password: "segredo-123" });
  });

  it("login inválido mostra a mensagem do servidor e permanece na tela", async () => {
    document.cookie = "csrftoken=tok; path=/";
    mockFetch({
      "GET /api/auth/me/": jsonResponse({ detail: "x" }, 401),
      "POST /api/auth/login/": jsonResponse({ detail: "Usuário ou senha inválidos." }, 400),
    });
    renderApp("/");
    await userEvent.type(await screen.findByLabelText("Usuário"), "ana");
    await userEvent.type(screen.getByLabelText("Senha"), "errada");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Usuário ou senha inválidos.");
    expect(screen.getByRole("heading", { name: "Entrar" })).toBeInTheDocument();
  });

  it("o botão Entrar fica desabilitado até preencher usuário e senha", async () => {
    mockFetch({ "GET /api/auth/me/": jsonResponse({ detail: "x" }, 401) });
    renderApp("/");
    expect(await screen.findByRole("button", { name: "Entrar" })).toBeDisabled();
  });

  it("sair encerra a sessão e volta ao login", async () => {
    document.cookie = "csrftoken=tok; path=/";
    mockFetch({
      "GET /api/auth/me/": jsonResponse(USER),
      "POST /api/auth/logout/": jsonResponse(null, 204),
      "GET /api/products/": emptyList,
    });
    renderApp("/cadastros");
    await userEvent.click(await screen.findByRole("button", { name: /sair/i }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Entrar" })).toBeInTheDocument());
  });

  it("sessão expirada (401 em uma chamada) devolve ao login", async () => {
    mockFetch({ "GET /api/auth/me/": jsonResponse(USER), "GET /api/products/": jsonResponse({ detail: "x" }, 401) });
    renderApp("/cadastros");
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
  });
});

describe("áreas", () => {
  it("área sem funcionalidade mostra a tela 'em construção'", async () => {
    mockFetch({ "GET /api/auth/me/": jsonResponse(USER) });
    renderApp("/qualidade");
    expect(await screen.findByText(/ainda não possui funcionalidades implementadas/i)).toBeInTheDocument();
  });

  it("endereço desconhecido mostra página não encontrada", async () => {
    mockFetch({ "GET /api/auth/me/": jsonResponse(USER) });
    renderApp("/nao-existe");
    expect(await screen.findByRole("heading", { name: /página não encontrada/i })).toBeInTheDocument();
  });

  it("cadastros lista produtos reais da API e avisa que é somente leitura", async () => {
    mockFetch({
      "GET /api/auth/me/": jsonResponse(USER),
      "GET /api/products/": jsonResponse({ count: 1, next: null, previous: null, results: [
        { id: 7, official_code: "PA-001", name: "Xarope", family: "Líquidos", sector: "", has_route: true, active: true } ] }),
    });
    renderApp("/cadastros");
    expect(await screen.findByText("PA-001")).toBeInTheDocument();
    expect(screen.getByText("Xarope")).toBeInTheDocument();
    expect(screen.getByText(/somente leitura nesta versão/i)).toBeInTheDocument();
  });

  it("otimização lista execuções e deixa claro que o motor é heurístico", async () => {
    mockFetch({
      "GET /api/auth/me/": jsonResponse(USER),
      "GET /api/scenarios/": jsonResponse({ count: 1, next: null, previous: null, results: [{ id: 3, name: "Base 2026" }] }),
      "GET /api/optimization-runs/": jsonResponse({ count: 1, next: null, previous: null, results: [{
        id: 9, scenario: 3, engine: "heuristic", status: "partial", objective: "demand", period_start: "2026-12-01",
        period_end: "2026-12-31", available_hours: "160.000", warnings: [], error_message: "", created_at: "2026-11-20T10:00:00Z",
        updated_at: "2026-11-20T10:00:00Z", result: { total_demand: "10000.000", planned_quantity: "5000.000", unmet_quantity: "5000.000" } }] }),
    });
    renderApp("/otimizacao");
    expect(await screen.findByText("Base 2026")).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Parcial")).toBeInTheDocument();
    expect(within(table).getAllByText("5.000")).toHaveLength(1);
    expect(screen.getByRole("heading", { name: /Executar Motor/i })).toBeInTheDocument();
  });
});
