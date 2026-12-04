import { Activity, Boxes, Cpu, Factory, Package, Route } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { overviewApi } from "../api/endpoints";
import { useApi } from "../api/useApi";
import { ErrorBanner, Notice, Spinner } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { runStatusLabel } from "../components/StatusBadge";
import { formatNumber } from "../lib/format";

const TEAL = "#14b8a6";
const NAVY = "#1b4467";

export function OverviewPage() {
  const { data, error, loading, reload } = useApi((signal) => overviewApi.get(signal), []);

  if (loading && !data) return <Spinner />;
  if (error && !data) return <ErrorBanner error={error} onRetry={reload} />;
  if (!data) return null;

  const { counts, data_gaps: gaps } = data;
  const familyData = data.products_by_family.slice(0, 10);
  const runData = Object.entries(data.runs_by_status).map(([status, total]) => ({ name: runStatusLabel(status), total }));
  const hasAnyData = Object.values(counts).some((value) => value > 0);

  return (
    <>
      <PageHeader title="Visão geral" subtitle="Indicadores calculados a partir dos dados cadastrados no sistema." />

      {!hasAnyData && (
        <Notice tone="info" title="Ainda não há dados cadastrados.">
          Cadastre produtos, equipamentos e rotas pelo Django Admin (ou importe a planilha) para ver os indicadores aqui.
        </Notice>
      )}

      <section className="stat-grid" aria-label="Contagens">
        <StatCard icon={Package} label="Produtos ativos" value={formatNumber(counts.products_active)} />
        <StatCard icon={Factory} label="Equipamentos ativos" value={formatNumber(counts.equipment_active)} />
        <StatCard icon={Route} label="Rotas ativas" value={formatNumber(counts.routes_active)} hint={`${formatNumber(counts.route_steps)} etapas`} />
        <StatCard icon={Activity} label="Registros de OEE" value={formatNumber(counts.oee_records)} />
        <StatCard icon={Boxes} label="Demandas cadastradas" value={formatNumber(counts.demands)} hint={`${formatNumber(counts.inventory_items)} itens de estoque`} />
        <StatCard icon={Cpu} label="Execuções do motor" value={formatNumber(counts.optimization_runs)} hint={`${formatNumber(counts.scenarios)} cenários`} />
      </section>

      <section className="two-col">
        <div className="panel">
          <h2>Produtos ativos por família</h2>
          {familyData.length === 0 ? (
            <p className="muted">Sem produtos ativos cadastrados.</p>
          ) : (
            <div className="chart" role="img" aria-label="Gráfico de barras: produtos ativos por família">
              <ResponsiveContainer width="100%" height={Math.max(180, familyData.length * 34)}>
                <BarChart data={familyData} layout="vertical" margin={{ left: 8, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} />
                  <YAxis type="category" dataKey="family" width={130} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Produtos" fill={TEAL} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          {data.products_by_family.length > 10 && <p className="muted small">Exibindo as 10 maiores de {data.products_by_family.length} famílias.</p>}
        </div>

        <div className="panel">
          <h2>Execuções do motor por status</h2>
          {runData.length === 0 ? (
            <p className="muted">Nenhuma execução registrada.</p>
          ) : (
            <div className="chart" role="img" aria-label="Gráfico de barras: execuções do motor por status">
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={runData} margin={{ left: 0, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="total" name="Execuções" fill={NAVY} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </section>

      <section className="panel">
        <h2>Lacunas nos dados</h2>
        <p className="muted small">O motor não assume valores que faltam: estas lacunas limitam os resultados.</p>
        <ul className="gap-list">
          <li className={gaps.active_equipment_without_oee > 0 ? "gap gap--warn" : "gap gap--ok"}>
            <strong>{formatNumber(gaps.active_equipment_without_oee)}</strong> equipamento(s) ativo(s) sem nenhum registro de OEE
          </li>
          <li className={gaps.active_products_without_active_route > 0 ? "gap gap--warn" : "gap gap--ok"}>
            <strong>{formatNumber(gaps.active_products_without_active_route)}</strong> produto(s) ativo(s) sem rota ativa
          </li>
        </ul>
      </section>

      <Notice title="O que ainda não está disponível">
        {data.notes[1] ?? "Meta × realizado, estoque disponível e gargalos dependem de módulos ainda não implementados."}
      </Notice>
    </>
  );
}
