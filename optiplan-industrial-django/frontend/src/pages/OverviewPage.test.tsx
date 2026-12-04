import { render, screen } from "@testing-library/react";
import { OverviewPage } from "./OverviewPage";
import { jsonResponse, mockFetch } from "../test/helpers";

const zero = { products_active: 0, equipment_active: 0, routes_active: 0, route_steps: 0, oee_records: 0, scenarios: 0, demands: 0, inventory_items: 0, purchase_orders: 0, optimization_runs: 0 };

describe("OverviewPage", () => {
  it("sem dados, avisa e não inventa números", async () => {
    mockFetch({ "GET /api/overview/": jsonResponse({
      counts: zero, products_by_family: [], runs_by_status: {}, oee_records_by_source: {},
      data_gaps: { active_equipment_without_oee: 0, active_products_without_active_route: 0 }, notes: ["a", "Meta × realizado indisponível."] }) });
    render(<OverviewPage />);
    expect(await screen.findByText(/ainda não há dados cadastrados/i)).toBeInTheDocument();
    expect(screen.getByText("Sem produtos ativos cadastrados.")).toBeInTheDocument();
    expect(screen.getByText("Nenhuma execução registrada.")).toBeInTheDocument();
    expect(screen.getByText("Meta × realizado indisponível.")).toBeInTheDocument();
  });

  it("exibe as contagens e as lacunas vindas da API", async () => {
    mockFetch({ "GET /api/overview/": jsonResponse({
      counts: { ...zero, products_active: 12, equipment_active: 8, routes_active: 10, route_steps: 31, oee_records: 40, optimization_runs: 2 },
      products_by_family: [{ family: "Líquidos", count: 12 }], runs_by_status: { partial: 2 }, oee_records_by_source: { manual: 40 },
      data_gaps: { active_equipment_without_oee: 3, active_products_without_active_route: 0 }, notes: ["a", "b"] }) });
    render(<OverviewPage />);
    expect(await screen.findByText("Produtos ativos")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("31 etapas")).toBeInTheDocument();
    expect(screen.getByText(/equipamento\(s\) ativo\(s\) sem nenhum registro de OEE/)).toBeInTheDocument();
    expect(screen.queryByText(/ainda não há dados cadastrados/i)).toBeNull();
  });

  it("mostra erro com opção de tentar novamente quando a API falha", async () => {
    mockFetch({ "GET /api/overview/": jsonResponse({ detail: "Erro interno." }, 500) });
    render(<OverviewPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Erro interno.");
    expect(screen.getByRole("button", { name: /tentar novamente/i })).toBeInTheDocument();
  });
});
