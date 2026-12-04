import { useState } from "react";
import { optimizationRunsApi, scenariosApi } from "../api/endpoints";
import type { OptimizationRun } from "../api/types";
import { useApi } from "../api/useApi";
import { DataTable, type Column } from "../components/DataTable";
import { Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { RunStatusBadge } from "../components/StatusBadge";
import { formatDate, formatDateTime, formatNumber } from "../lib/format";

const PAGE_SIZE = 25;
const ENGINE_LABEL: Record<string, string> = { heuristic: "Heurístico", cp_sat: "OR-Tools CP-SAT" };

export function OptimizationPage() {
  const [page, setPage] = useState(1);
  const runs = useApi((signal) => optimizationRunsApi.list({ page, page_size: PAGE_SIZE }, signal), [page]);
  const scenarios = useApi((signal) => scenariosApi.list({ page_size: 200 }, signal), []);
  const scenarioName = new Map(scenarios.data?.results.map((s) => [s.id, s.name]) ?? []);

  const columns: Column<OptimizationRun>[] = [
    { key: "id", header: "Execução", render: (r) => `#${r.id}` },
    { key: "scenario", header: "Cenário", render: (r) => scenarioName.get(r.scenario) ?? `Cenário #${r.scenario}` },
    { key: "period", header: "Período", render: (r) => `${formatDate(r.period_start)} a ${formatDate(r.period_end)}` },
    { key: "engine", header: "Motor", render: (r) => ENGINE_LABEL[r.engine] ?? r.engine },
    { key: "status", header: "Status", render: (r) => <RunStatusBadge status={r.status} /> },
    { key: "demand", header: "Demanda total", align: "right", render: (r) => formatNumber(r.result?.total_demand) },
    { key: "planned", header: "Planejado", align: "right", render: (r) => formatNumber(r.result?.planned_quantity) },
    { key: "unmet", header: "Não atendido", align: "right", render: (r) => formatNumber(r.result?.unmet_quantity) },
    { key: "when", header: "Atualizada em", render: (r) => formatDateTime(r.updated_at) },
  ];

  return (
    <>
      <PageHeader title="Otimização" subtitle="Execuções do motor de planejamento já registradas." />
      <Notice tone="warn" title="Somente consulta.">
        O motor atual é uma heurística gulosa, sem otimização matemática (CP-SAT ainda não implementado). A criação e a execução de
        cenários por esta tela ficam para depois das correções do motor previstas na Etapa 3.
      </Notice>
      <DataTable<OptimizationRun> caption="Execuções de otimização" columns={columns} rowKey={(r) => r.id}
        rows={runs.data?.results ?? null} loading={runs.loading} error={runs.error} onRetry={runs.reload}
        page={page} pageSize={PAGE_SIZE} total={runs.data?.count ?? 0} onPageChange={setPage}
        emptyTitle="Nenhuma execução registrada." emptyHint="As execuções criadas pela API ou pelo Admin aparecerão aqui." />
    </>
  );
}
