import { useEffect, useState } from "react";
import { equipmentApi, productsApi } from "../api/endpoints";
import type { Equipment, Product } from "../api/types";
import { useApi } from "../api/useApi";
import { DataTable, type Column } from "../components/DataTable";
import { Notice } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";
import { EMPTY, formatPercent } from "../lib/format";

type Tab = "products" | "equipment";
const PAGE_SIZE = 25;

const productColumns: Column<Product>[] = [
  { key: "code", header: "Código oficial", render: (p) => <code>{p.official_code}</code> },
  { key: "name", header: "Produto", render: (p) => p.name },
  { key: "family", header: "Família", render: (p) => p.family || EMPTY },
  { key: "sector", header: "Setor", render: (p) => p.sector || EMPTY },
  { key: "route", header: "Rota", render: (p) => <StatusBadge tone={p.has_route ? "ok" : "neutral"}>{p.has_route ? "Com rota" : "Sem rota"}</StatusBadge> },
  { key: "active", header: "Situação", render: (p) => <StatusBadge tone={p.active ? "ok" : "neutral"}>{p.active ? "Ativo" : "Inativo"}</StatusBadge> },
];

const equipmentColumns: Column<Equipment>[] = [
  { key: "name", header: "Equipamento", render: (e) => e.name },
  { key: "tag", header: "TAG", render: (e) => e.tag ? <code>{e.tag}</code> : EMPTY },
  { key: "sector", header: "Setor", render: (e) => e.sector || EMPTY },
  { key: "stage", header: "Etapa padrão", render: (e) => e.stage || EMPTY },
  { key: "oee", header: "OEE no cadastro", align: "right", render: (e) => formatPercent(e.oee) },
  { key: "shift", header: "Regime de turno", render: (e) => e.shift_regime || EMPTY },
  { key: "active", header: "Situação", render: (e) => <StatusBadge tone={e.active ? "ok" : "neutral"}>{e.active ? "Ativo" : "Inativo"}</StatusBadge> },
];

export function CatalogPage() {
  const [tab, setTab] = useState<Tab>("products");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => setPage(1), [tab, debounced]);

  const products = useApi(
    (signal) => (tab === "products" ? productsApi.list({ page, page_size: PAGE_SIZE, search: debounced }, signal) : Promise.resolve(null)),
    [tab, page, debounced],
  );
  const equipment = useApi(
    (signal) => (tab === "equipment" ? equipmentApi.list({ page, page_size: PAGE_SIZE, search: debounced }, signal) : Promise.resolve(null)),
    [tab, page, debounced],
  );
  const current = tab === "products" ? products : equipment;

  return (
    <>
      <PageHeader title="Cadastros" subtitle="Consulta dos cadastros mestres existentes." />
      <Notice title="Somente leitura nesta versão.">
        A criação e a edição continuam no <a href="/admin/">Django Admin</a>. Rotas, linhas, turnos e calendários ainda não têm tela própria.
      </Notice>

      <div className="toolbar">
        <div role="tablist" aria-label="Tipo de cadastro" className="tabs">
          <button role="tab" type="button" aria-selected={tab === "products"} className={tab === "products" ? "tab tab--active" : "tab"} onClick={() => setTab("products")}>Produtos</button>
          <button role="tab" type="button" aria-selected={tab === "equipment"} className={tab === "equipment" ? "tab tab--active" : "tab"} onClick={() => setTab("equipment")}>Equipamentos</button>
        </div>
        <input type="search" className="search" placeholder={tab === "products" ? "Buscar por código, nome ou família" : "Buscar por nome, setor ou etapa"}
          aria-label="Buscar" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>

      {tab === "products" ? (
        <DataTable<Product> caption="Produtos cadastrados" columns={productColumns} rowKey={(p) => p.id}
          rows={products.data?.results ?? null} loading={products.loading} error={products.error} onRetry={products.reload}
          page={page} pageSize={PAGE_SIZE} total={products.data?.count ?? 0} onPageChange={setPage}
          emptyTitle="Nenhum produto encontrado." emptyHint={debounced ? "Ajuste o termo de busca." : "Cadastre produtos pelo Django Admin ou importe a planilha."} />
      ) : (
        <DataTable<Equipment> caption="Equipamentos cadastrados" columns={equipmentColumns} rowKey={(e) => e.id}
          rows={equipment.data?.results ?? null} loading={equipment.loading} error={equipment.error} onRetry={equipment.reload}
          page={page} pageSize={PAGE_SIZE} total={equipment.data?.count ?? 0} onPageChange={setPage}
          emptyTitle="Nenhum equipamento encontrado." emptyHint={debounced ? "Ajuste o termo de busca." : "Cadastre equipamentos pelo Django Admin ou importe a planilha."} />
      )}
      <span className="sr-only" aria-live="polite">{current.loading ? "Carregando" : ""}</span>
    </>
  );
}
