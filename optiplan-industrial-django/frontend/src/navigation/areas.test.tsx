import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { Sidebar } from "../components/Layout";
import { AREAS } from "./areas";

describe("navegação", () => {
  it("define exatamente as 12 áreas pedidas, com caminhos únicos", () => {
    expect(AREAS.map((a) => a.label)).toEqual([
      "Visão geral", "Cadastros", "Demanda e metas", "Estoque", "Compras", "Produção",
      "Monitoramento", "Manutenção", "Qualidade", "Otimização", "Centro de decisão", "Administração",
    ]);
    expect(new Set(AREAS.map((a) => a.path)).size).toBe(12);
  });

  it("só marca como parcial o que tem tela funcional", () => {
    expect(AREAS.filter((a) => a.status === "partial").map((a) => a.key).sort())
      .toEqual(["admin", "master-data", "optimization", "overview"]);
  });

  it("toda área planejada informa o que está previsto", () => {
    for (const area of AREAS) expect(area.planned.length).toBeGreaterThan(0);
  });

  it("o menu lateral lista as 12 áreas e rotula o estado de cada uma", () => {
    render(<MemoryRouter initialEntries={["/cadastros"]}><Sidebar open onNavigate={() => {}} /></MemoryRouter>);
    const nav = screen.getByRole("navigation", { name: /navegação principal/i });
    expect(within(nav).getAllByRole("link")).toHaveLength(12);
    expect(within(nav).getAllByText("Em breve")).toHaveLength(8);
    expect(within(nav).getAllByText("Parcial")).toHaveLength(4);
    expect(within(nav).getByRole("link", { name: /Cadastros/ })).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("Industrial Intelligence Platform")).toBeInTheDocument();
  });
});
