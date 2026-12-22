import { useState } from "react";
import { Activity, BarChart3, Cpu, Gauge } from "lucide-react";
import { optimizationRunsApi, scenariosApi } from "../api/endpoints";
import type { OptimizationRun } from "../api/types";
import { useApi } from "../api/useApi";
import { DataTable, type Column } from "../components/DataTable";
import { Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { RunStatusBadge } from "../components/StatusBadge";
import { formatDate, formatDateTime, formatNumber, formatPercent } from "../lib/format";

const PAGE_SIZE = 25;

export function OptimizationPage() {
  const [page, setPage] = useState(1);
  const [scenarioName, setScenarioName] = useState("");
  const [routeMode, setRouteMode] = useState("master_only");
  const [oeeRef, setOeeRef] = useState("cogtive");

  const [selectedScenario, setSelectedScenario] = useState<string>("");
  const [execMode, setExecMode] = useState<"operational" | "parity">("operational");
  const [execObjective, setExecObjective] = useState<"units" | "legacy" | "value">("units");
  const [periodStart, setPeriodStart] = useState("2026-12-01");
  const [periodEnd, setPeriodEnd] = useState("2026-12-31");
  const [availableHours, setAvailableHours] = useState("160");

  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<OptimizationRun | null>(null);
  const [compareRun, setCompareRun] = useState<OptimizationRun | null>(null);

  const runs = useApi((signal) => optimizationRunsApi.list({ page, page_size: PAGE_SIZE }, signal), [page]);
  const scenarios = useApi((signal) => scenariosApi.list({ page_size: 200 }, signal), []);
  const scenarioNameMap = new Map(scenarios.data?.results.map((s) => [s.id, s.name]) ?? []);

  async function handleCreateScenario(e: React.FormEvent) {
    e.preventDefault();
    if (!scenarioName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      const sc = await scenariosApi.create({
        name: scenarioName.trim(),
        route_selection_mode: routeMode,
        oee_reference: oeeRef,
        active: true,
      });
      setScenarioName("");
      setSelectedScenario(String(sc.id));
      scenarios.reload();
      setMsg(`Cenário '${sc.name}' criado.`);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Erro ao criar cenário.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunEngine(e: React.FormEvent) {
    e.preventDefault();
    const scId = Number(selectedScenario || scenarios.data?.results[0]?.id);
    if (!scId) {
      setErr("Crie ou selecione um cenário antes de executar.");
      return;
    }
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const created = await optimizationRunsApi.create({
        scenario: scId,
        engine: "cp_sat",
        objective: execObjective,
        period_start: periodStart,
        period_end: periodEnd,
        available_hours: availableHours,
      });
      const executed = await optimizationRunsApi.execute(created.id, {
        mode: execMode,
        objective: execObjective,
        solver: "highs_direct",
      });
      setSelectedRun(executed);
      runs.reload();
      setMsg(`Execução #${executed.id} concluída (${executed.status}) em modo ${execMode}.`);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Erro ao executar motor.");
    } finally {
      setBusy(false);
    }
  }

  const columns: Column<OptimizationRun>[] = [
    { key: "id", header: "Execução", render: (r) => `#${r.id}` },
    { key: "scenario", header: "Cenário", render: (r) => scenarioNameMap.get(r.scenario) ?? `Cenário #${r.scenario}` },
    { key: "mode", header: "Modo", render: (r) => String(r.result?.mode || r.engine) },
    { key: "period", header: "Período", render: (r) => `${formatDate(r.period_start)} a ${formatDate(r.period_end)}` },
    { key: "status", header: "Status", render: (r) => <RunStatusBadge status={r.status} /> },
    { key: "planned", header: "Vol. Planejado", align: "right", render: (r) => formatNumber(r.result?.totals?.volume_planejado_caixas ?? r.result?.planned_quantity) },
    { key: "when", header: "Atualizada em", render: (r) => formatDateTime(r.updated_at) },
    {
      key: "actions",
      header: "Ações",
      render: (r) => (
        <div className="toolbar" style={{ gap: "0.4rem" }}>
          <button type="button" className="btn-secondary" onClick={() => setSelectedRun(r)}>Ver resultados</button>
          <button type="button" className="btn-secondary" onClick={() => setCompareRun(r)}>Comparar</button>
        </div>
      ),
    },
  ];

  return (
    <>
      <PageHeader title="Cenários e Motor de Planejamento" subtitle="Montagem de cenários, execução do optiplan_engine (Paridade V10 / Operacional) e análise de gargalos." />
      {msg && <Notice tone="info" title="Status">{msg}</Notice>}
      {err && <Notice tone="warn" title="Erro">{err}</Notice>}

      <section className="card" style={{ marginBottom: "1rem", padding: "1rem" }}>
        <h3>1. Novo Cenário</h3>
        <form onSubmit={handleCreateScenario} className="toolbar" style={{ gap: "0.75rem", flexWrap: "wrap" }}>
          <input type="text" placeholder="Nome do cenário..." value={scenarioName} onChange={(e) => setScenarioName(e.target.value)} />
          <select value={routeMode} onChange={(e) => setRouteMode(e.target.value)}>
            <option value="master_only">Somente rotas mestre (Tabela5)</option>
            <option value="master_and_selected">Mestre + variantes selecionadas</option>
            <option value="variants_only">Somente variantes selecionadas (Rotas_Abertas)</option>
          </select>
          <select value={oeeRef} onChange={(e) => setOeeRef(e.target.value)}>
            <option value="cogtive">OEE COGTIVE</option>
            <option value="manual">OEE Manual</option>
            <option value="plan_2026">OEE Plano 2026</option>
            <option value="historical">OEE Histórico</option>
          </select>
          <button type="submit" className="btn-secondary" disabled={busy}>Criar cenário</button>
        </form>

        <h3 style={{ marginTop: "1rem" }}>2. Executar Motor (optiplan_engine)</h3>
        <form onSubmit={handleRunEngine} className="toolbar" style={{ gap: "0.75rem", flexWrap: "wrap" }}>
          <select value={selectedScenario} onChange={(e) => setSelectedScenario(e.target.value)}>
            <option value="">Selecionar cenário...</option>
            {scenarios.data?.results.map((s) => (
              <option key={s.id} value={s.id}>{s.name} ({s.route_selection_mode})</option>
            ))}
          </select>
          <select value={execMode} onChange={(e) => setExecMode(e.target.value as "operational" | "parity")}>
            <option value="operational">Modo Operacional (Tabela5 + Alternativas)</option>
            <option value="parity">Modo Paridade V10 (Rotas_Abertas)</option>
          </select>
          <select value={execObjective} onChange={(e) => setExecObjective(e.target.value as "units" | "legacy" | "value")}>
            <option value="units">Objetivo: Unidades</option>
            <option value="legacy">Objetivo: Legado V10</option>
          </select>
          <input type="date" value={periodStart} onChange={(e) => setPeriodStart(e.target.value)} />
          <input type="date" value={periodEnd} onChange={(e) => setPeriodEnd(e.target.value)} />
          <input type="number" value={availableHours} onChange={(e) => setAvailableHours(e.target.value)} style={{ width: "90px" }} />
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? "Executando..." : "Executar planejamento"}
          </button>
        </form>
      </section>

      <DataTable<OptimizationRun>
        caption="Execuções registradas"
        columns={columns}
        rowKey={(r) => r.id}
        rows={runs.data?.results ?? null}
        loading={runs.loading}
        error={runs.error}
        onRetry={runs.reload}
        page={page}
        pageSize={PAGE_SIZE}
        total={runs.data?.count ?? 0}
        onPageChange={setPage}
        emptyTitle="Nenhuma execução registrada."
      />

      {selectedRun && (
        <section className="card" style={{ marginTop: "1rem", padding: "1rem" }}>
          <h3>Resultados da Execução #{selectedRun.id} ({String(selectedRun.result?.mode || selectedRun.engine)})</h3>
          <div className="kpi-grid">
            <StatCard label="Demanda (cx)" value={formatNumber(selectedRun.result?.totals?.demanda_caixas)} icon={BarChart3} />
            <StatCard label="Planejado (cx)" value={formatNumber(selectedRun.result?.totals?.volume_planejado_caixas)} icon={Activity} />
            <StatCard label="Cobertura" value={formatPercent(selectedRun.result?.totals?.cobertura ?? null)} icon={Gauge} />
            <StatCard label="Versão motor" value={String(selectedRun.result?.engine_version || "-")} icon={Cpu} />
          </div>

          {selectedRun.warnings?.length > 0 && (
            <Notice tone="warn" title="Alertas / Restrições">
              {selectedRun.warnings.map((w, idx) => <div key={idx}>{String(w)}</div>)}
            </Notice>
          )}

          {selectedRun.result?.equipment_load && selectedRun.result.equipment_load.length > 0 && (
            <>
              <h4>Carga e Gargalos por Equipamento</h4>
              <table className="data-table">
                <thead>
                  <tr><th>Equipamento</th><th>Carga (h)</th><th>Capacidade (h)</th><th>Utilização</th></tr>
                </thead>
                <tbody>
                  {selectedRun.result.equipment_load.map((eq, i) => (
                    <tr key={i}>
                      <td>{eq.equipamento}</td>
                      <td>{formatNumber(eq.carga_h)}</td>
                      <td>{formatNumber(eq.capacidade_h)}</td>
                      <td>{formatPercent(eq.utilizacao)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </section>
      )}

      {selectedRun && compareRun && (
        <section className="card" style={{ marginTop: "1rem", padding: "1rem" }}>
          <h3>Comparação: Execução #{selectedRun.id} vs #{compareRun.id}</h3>
          <table className="data-table">
            <thead>
              <tr><th>Indicador</th><th>#{selectedRun.id} ({String(selectedRun.result?.mode)})</th><th>#{compareRun.id} ({String(compareRun.result?.mode)})</th></tr>
            </thead>
            <tbody>
              <tr>
                <td>Volume Planejado (cx)</td>
                <td>{formatNumber(selectedRun.result?.totals?.volume_planejado_caixas)}</td>
                <td>{formatNumber(compareRun.result?.totals?.volume_planejado_caixas)}</td>
              </tr>
              <tr>
                <td>Cobertura</td>
                <td>{formatPercent(selectedRun.result?.totals?.cobertura ?? null)}</td>
                <td>{formatPercent(compareRun.result?.totals?.cobertura ?? null)}</td>
              </tr>
              <tr>
                <td>Lotes</td>
                <td>{formatNumber(selectedRun.result?.totals?.lotes)}</td>
                <td>{formatNumber(compareRun.result?.totals?.lotes)}</td>
              </tr>
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
