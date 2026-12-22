import { useState } from "react";
import { equipmentApi, oeeApi } from "../api/endpoints";
import type { OEERecord } from "../api/types";
import { useApi } from "../api/useApi";
import { DataTable, type Column } from "../components/DataTable";
import { Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime, formatPercent } from "../lib/format";

export function OeePage() {
  const [onlyCurrent, setOnlyCurrent] = useState(true);
  const [equipmentId, setEquipmentId] = useState<string>("");
  const [oeeValue, setOeeValue] = useState<string>("0.85");
  const [justification, setJustification] = useState<string>("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const equipments = useApi((signal) => equipmentApi.list({ page_size: 200 }, signal), []);
  const records = useApi(
    (signal) =>
      oeeApi.list(
        { page_size: 100, current: onlyCurrent ? "true" : undefined, equipment: equipmentId || undefined },
        signal,
      ),
    [onlyCurrent, equipmentId],
  );

  async function handleCreateManual(e: React.FormEvent) {
    e.preventDefault();
    if (!equipmentId || !justification.trim()) {
      setErr("Selecione o equipamento e informe a justificativa obrigatória.");
      return;
    }
    setErr(null);
    setMsg(null);
    const currentForEq = records.data?.results.find(
      (r) => String(r.equipment) === equipmentId && r.is_current,
    );
    try {
      await oeeApi.create({
        equipment: Number(equipmentId),
        value: oeeValue,
        source: "manual",
        supersedes: currentForEq?.id ?? null,
        justification: justification.trim(),
      });
      setJustification("");
      setMsg("Novo registro manual de OEE criado (histórico anterior preservado de forma imutável).");
      records.reload();
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Erro ao registrar OEE manual.");
    }
  }

  const columns: Column<OEERecord>[] = [
    { key: "eq", header: "Equipamento", render: (r) => r.equipment_name },
    { key: "val", header: "OEE", align: "right", render: (r) => formatPercent(r.value) },
    { key: "src", header: "Origem", render: (r) => <StatusBadge tone={r.source === "manual" ? "info" : "neutral"}>{r.source}</StatusBadge> },
    { key: "st", header: "Validação", render: (r) => <StatusBadge tone={r.validation_status === "ok" ? "ok" : "warn"}>{r.validation_status}</StatusBadge> },
    { key: "cur", header: "Status", render: (r) => <StatusBadge tone={r.is_current ? "ok" : "neutral"}>{r.is_current ? "Vigente" : "Substituído"}</StatusBadge> },
    { key: "just", header: "Justificativa", render: (r) => r.justification || "-" },
    { key: "usr", header: "Usuário", render: (r) => r.created_by_username || "-" },
    { key: "when", header: "Data", render: (r) => formatDateTime(r.created_at) },
  ];

  return (
    <>
      <PageHeader title="OEE e Histórico Imutável" subtitle="Consulta do valor importado vs manual vigente e trilha auditável de alterações." />
      {msg && <Notice tone="info" title="Sucesso">{msg}</Notice>}
      {err && <Notice tone="warn" title="Erro">{err}</Notice>}

      <section className="card" style={{ marginBottom: "1rem", padding: "1rem" }}>
        <h3>Novo registro manual de OEE</h3>
        <form onSubmit={handleCreateManual} className="toolbar" style={{ gap: "0.75rem", flexWrap: "wrap" }}>
          <select value={equipmentId} onChange={(e) => setEquipmentId(e.target.value)}>
            <option value="">Todos / Selecione equipamento...</option>
            {equipments.data?.results.map((eq) => (
              <option key={eq.id} value={eq.id}>{eq.name}</option>
            ))}
          </select>
          <input
            type="number"
            step="0.0001"
            min="0"
            max="1"
            value={oeeValue}
            onChange={(e) => setOeeValue(e.target.value)}
            placeholder="0.85 (fração 0..1)"
          />
          <input
            type="text"
            value={justification}
            onChange={(e) => setJustification(e.target.value)}
            placeholder="Justificativa obrigatória..."
            style={{ minWidth: "260px" }}
          />
          <button type="submit" className="btn-primary">Registrar OEE manual</button>
        </form>
      </section>

      <div className="toolbar" style={{ marginBottom: "0.5rem" }}>
        <label style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <input type="checkbox" checked={onlyCurrent} onChange={(e) => setOnlyCurrent(e.target.checked)} />
          Exibir apenas registros vigentes (desmarque para ver histórico completo)
        </label>
      </div>

      <DataTable<OEERecord>
        caption="Registros de OEE"
        columns={columns}
        rowKey={(r) => r.id}
        rows={records.data?.results ?? null}
        loading={records.loading}
        error={records.error}
        onRetry={records.reload}
        page={1}
        pageSize={100}
        total={records.data?.count ?? 0}
        onPageChange={() => {}}
        emptyTitle="Nenhum registro de OEE encontrado."
      />
    </>
  );
}
