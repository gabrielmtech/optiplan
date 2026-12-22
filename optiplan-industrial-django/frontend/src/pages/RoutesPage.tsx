import { useEffect, useState } from "react";
import { routesApi } from "../api/endpoints";
import type { ProductRoute } from "../api/types";
import { useApi } from "../api/useApi";
import { EmptyState, ErrorBanner, Spinner } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";
import { EMPTY, formatNumber } from "../lib/format";

export function RoutesPage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [kindFilter, setKindFilter] = useState<string>("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => setPage(1), [debounced, kindFilter]);

  const routes = useApi(
    (signal) => routesApi.list({ page, page_size: 20, search: debounced, route_kind: kindFilter || undefined }, signal),
    [page, debounced, kindFilter],
  );

  return (
    <>
      <PageHeader title="Rotas Industriais" subtitle="Consulta de rotas mestre (Tabela5), variantes (Rotas_Abertas), equipamentos alternativos e indicadores originais." />

      <div className="toolbar" style={{ marginBottom: "1rem", gap: "0.75rem", flexWrap: "wrap" }}>
        <input
          type="search"
          placeholder="Buscar por código ou nome do produto (ex: 942, 941, 1859)..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ minWidth: "320px" }}
        />
        <select value={kindFilter} onChange={(e) => setKindFilter(e.target.value)}>
          <option value="">Todos os tipos</option>
          <option value="master">Rota mestre (Tabela5)</option>
          <option value="simulation_variant">Variante de simulação (Rotas_Abertas)</option>
        </select>
      </div>

      {routes.loading && <Spinner />}
      {routes.error && <ErrorBanner error={routes.error} onRetry={routes.reload} />}
      {!routes.loading && !routes.error && (routes.data?.results.length ?? 0) === 0 && (
        <EmptyState title="Nenhuma rota encontrada." hint="Importe uma planilha V10 ou ajuste o filtro de busca." />
      )}

      {routes.data?.results.map((route: ProductRoute) => (
        <section key={route.id} className="card" style={{ marginBottom: "1rem", padding: "1rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
            <div>
              <strong><code>{route.product_code}</code> — {route.product_name}</strong>
              <div style={{ fontSize: "0.9rem", opacity: 0.8 }}>
                {route.name} {route.route_index ? `(IndiceRota: ${route.route_index})` : ""}
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
              <StatusBadge tone={route.route_kind === "master" ? "ok" : "info"}>
                {route.route_kind === "master" ? "Mestre (Tabela5)" : "Variante (Rotas_Abertas)"}
              </StatusBadge>
              <StatusBadge tone={route.is_operational_eligible ? "ok" : "neutral"}>
                {route.is_operational_eligible ? "Elegível" : "Somente simulação"}
              </StatusBadge>
            </div>
          </div>

          <div style={{ marginTop: "0.5rem", fontSize: "0.85rem", display: "flex", gap: "1rem", flexWrap: "wrap" }}>
            <span>Rota Considerada: <b>{route.rota_considerada || EMPTY}</b></span>
            <span>Status Rota: <b>{route.status_rota || EMPTY}</b></span>
            <span>Rota Oficial: <b>{route.rota_oficial || EMPTY}</b></span>
            <span>Ref considerar rota: <b>{route.ref_considerar_rota || EMPTY}</b></span>
            <span>Considera na Meta PCP: <b>{route.considera_na_meta_pcp || EMPTY}</b></span>
          </div>

          <table className="data-table" style={{ marginTop: "0.75rem" }}>
            <thead>
              <tr>
                <th>Seq.</th>
                <th>Etapa</th>
                <th>Equipamentos elegíveis</th>
                <th>Papel</th>
                <th>Velocidade (un/h)</th>
                <th>Lote padrão</th>
              </tr>
            </thead>
            <tbody>
              {route.steps.map((step) =>
                step.eligible_equipments.length > 0 ? (
                  step.eligible_equipments.map((eq, idx) => (
                    <tr key={eq.id}>
                      <td>{idx === 0 ? step.sequence : ""}</td>
                      <td>{idx === 0 ? step.stage : ""}</td>
                      <td>{eq.equipment_name} {eq.equipment_tag ? <code>({eq.equipment_tag})</code> : null}</td>
                      <td>
                        <StatusBadge tone={eq.is_official ? "ok" : "neutral"}>
                          {eq.role}
                        </StatusBadge>
                      </td>
                      <td>{formatNumber(eq.speed_units_hour)}</td>
                      <td>{formatNumber(eq.standard_batch)}</td>
                    </tr>
                  ))
                ) : (
                  <tr key={step.id}>
                    <td>{step.sequence}</td>
                    <td>{step.stage}</td>
                    <td>{step.equipment_name || EMPTY}</td>
                    <td>-</td>
                    <td>-</td>
                    <td>-</td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </section>
      ))}
    </>
  );
}
