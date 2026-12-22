import { useState } from "react";
import { AlertTriangle, Boxes, Cpu, Database, GitCompareArrows, Package } from "lucide-react";
import { equipmentApi, importIssuesApi, importsApi } from "../api/endpoints";
import type { ImportBatch, ImportIssue, ImportPreview } from "../api/types";
import { useApi } from "../api/useApi";
import { DataTable, type Column } from "../components/DataTable";
import { Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime } from "../lib/format";

export function ImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [issueStatusFilter, setIssueStatusFilter] = useState<string>("pending");
  const [selectedEqByIssue, setSelectedEqByIssue] = useState<Record<number, number>>({});

  const batches = useApi((signal) => importsApi.list({ page_size: 20 }, signal), []);
  const issues = useApi(
    (signal) => importIssuesApi.list({ page_size: 50, resolution_status: issueStatusFilter || undefined }, signal),
    [issueStatusFilter],
  );
  const equipments = useApi((signal) => equipmentApi.list({ page_size: 200 }, signal), []);

  async function handlePreview() {
    if (!file) return;
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await importsApi.preview(file);
      setPreview(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Erro ao pré-analisar planilha.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm() {
    if (!preview) return;
    setBusy(true);
    setErr(null);
    try {
      const batch = await importsApi.confirm({ upload_id: preview.upload_id, filename: preview.filename });
      setPreview(null);
      setFile(null);
      setMsg(`Lote #${batch.id} importado com sucesso (${batch.products_created} produtos criados, ${batch.routes_created} rotas, ${batch.oee_created} OEEs).`);
      batches.reload();
      issues.reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Erro ao confirmar importação.");
    } finally {
      setBusy(false);
    }
  }

  async function handleResolveIssue(issue: ImportIssue) {
    const eqId = selectedEqByIssue[issue.id];
    setErr(null);
    try {
      await importIssuesApi.resolve(issue.id, {
        equipment_id: eqId || undefined,
        resolution_status: "resolved",
      });
      issues.reload();
      setMsg(`Ocorrência #${issue.id} marcada como resolvida.`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Erro ao resolver ocorrência.");
    }
  }

  const batchColumns: Column<ImportBatch>[] = [
    { key: "id", header: "Lote", render: (b) => `#${b.id}` },
    { key: "file", header: "Arquivo", render: (b) => b.filename },
    { key: "status", header: "Status", render: (b) => <StatusBadge tone="ok">{b.status}</StatusBadge> },
    { key: "prod", header: "Produtos (+)", align: "right", render: (b) => b.products_created },
    { key: "eq", header: "Equip.", align: "right", render: (b) => b.equipment_created },
    { key: "routes", header: "Rotas", align: "right", render: (b) => b.routes_created },
    { key: "oee", header: "OEEs", align: "right", render: (b) => b.oee_created },
    { key: "issues", header: "Ocorrências", align: "right", render: (b) => b.issues_count },
    { key: "when", header: "Data", render: (b) => formatDateTime(b.created_at) },
  ];

  const issueColumns: Column<ImportIssue>[] = [
    { key: "sev", header: "Sev.", render: (i) => <StatusBadge tone={i.severity === "error" ? "danger" : "warn"}>{i.severity}</StatusBadge> },
    { key: "code", header: "Código", render: (i) => <code>{i.code}</code> },
    { key: "loc", header: "Aba / Linha", render: (i) => `${i.sheet_name || "-"}:${i.source_row ?? "-"}` },
    { key: "raw", header: "Identificador", render: (i) => i.raw_identifier || "-" },
    { key: "msg", header: "Mensagem", render: (i) => i.message },
    {
      key: "action",
      header: "Conciliação manual",
      render: (i) =>
        i.resolution_status === "pending" ? (
          <div className="toolbar" style={{ gap: "0.4rem" }}>
            {(i.code === "EQUIPAMENTO_NAO_CADASTRADO" || i.code === "EQUIPAMENTO_CENARIO_NAO_CADASTRADO") && (
              <select
                value={selectedEqByIssue[i.id] ?? ""}
                onChange={(e) => setSelectedEqByIssue({ ...selectedEqByIssue, [i.id]: Number(e.target.value) })}
              >
                <option value="">Selecionar equipamento...</option>
                {equipments.data?.results.map((eq) => (
                  <option key={eq.id} value={eq.id}>{eq.name}</option>
                ))}
              </select>
            )}
            <button type="button" className="btn-secondary" onClick={() => handleResolveIssue(i)}>
              Resolver
            </button>
          </div>
        ) : (
          <StatusBadge tone="ok">{i.resolution_status}</StatusBadge>
        ),
    },
  ];

  return (
    <>
      <PageHeader title="Importação V10" subtitle="Pré-análise (dry-run), conciliação e carga transacional de planilhas V10." />
      {msg && <Notice tone="info" title="Sucesso">{msg}</Notice>}
      {err && <Notice tone="warn" title="Erro">{err}</Notice>}

      <section className="card" style={{ marginBottom: "1rem", padding: "1rem" }}>
        <h3>1. Upload e Pré-análise</h3>
        <div className="toolbar" style={{ gap: "0.75rem", flexWrap: "wrap" }}>
          <input
            type="file"
            accept=".xlsm,.xlsx"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setPreview(null);
            }}
          />
          <button type="button" className="btn-primary" disabled={!file || busy} onClick={handlePreview}>
            {busy ? "Analisando..." : "Executar pré-análise (dry-run)"}
          </button>
          {preview && (
            <button type="button" className="btn-primary" disabled={busy} onClick={handleConfirm}>
              Confirmar importação no banco
            </button>
          )}
        </div>

        {preview && (
          <div style={{ marginTop: "1rem" }}>
            <div className="kpi-grid">
              <StatCard label="Produtos válidos" value={String(preview.summary.products_valid)} icon={Package} />
              <StatCard label="Produtos em conflito" value={String(preview.summary.products_conflicted)} icon={AlertTriangle} />
              <StatCard label="Equipamentos" value={String(preview.summary.equipments_valid)} icon={Cpu} />
              <StatCard label="Etapas Tabela5" value={String(preview.summary.master_step_rows)} icon={Database} />
              <StatCard label="Etapas Rotas_Abertas" value={String(preview.summary.variant_step_rows)} icon={GitCompareArrows} />
              <StatCard label="Equip. sem match" value={String(preview.unresolved_equipments.length)} icon={Boxes} />
            </div>
            {preview.unresolved_equipments.length > 0 && (
              <Notice tone="warn" title="Equipamentos divergentes detectados (não serão auto-associados)">
                {preview.unresolved_equipments.join(", ")}
              </Notice>
            )}
          </div>
        )}
      </section>

      <DataTable<ImportBatch>
        caption="Histórico de lotes importados"
        columns={batchColumns}
        rowKey={(b) => b.id}
        rows={batches.data?.results ?? null}
        loading={batches.loading}
        error={batches.error}
        onRetry={batches.reload}
        page={1}
        pageSize={20}
        total={batches.data?.count ?? 0}
        onPageChange={() => {}}
        emptyTitle="Nenhum lote importado ainda."
      />

      <div className="toolbar" style={{ marginTop: "1.5rem", marginBottom: "0.5rem" }}>
        <h3>Ocorrências de Importação</h3>
        <select value={issueStatusFilter} onChange={(e) => setIssueStatusFilter(e.target.value)}>
          <option value="pending">Pendentes</option>
          <option value="resolved">Resolvidas</option>
          <option value="">Todas</option>
        </select>
      </div>

      <DataTable<ImportIssue>
        caption="Ocorrências registradas"
        columns={issueColumns}
        rowKey={(i) => i.id}
        rows={issues.data?.results ?? null}
        loading={issues.loading}
        error={issues.error}
        onRetry={issues.reload}
        page={1}
        pageSize={50}
        total={issues.data?.count ?? 0}
        onPageChange={() => {}}
        emptyTitle="Nenhuma ocorrência encontrada."
      />
    </>
  );
}
