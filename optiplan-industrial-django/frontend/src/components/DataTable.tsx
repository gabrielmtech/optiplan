import type { ReactNode } from "react";
import { EmptyState, ErrorBanner, Spinner } from "./Feedback";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  align?: "left" | "right";
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[] | null;
  rowKey: (row: T) => string | number;
  loading?: boolean;
  error?: Error | null;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyHint?: string;
  caption: string;
  page?: number;
  pageSize?: number;
  total?: number;
  onPageChange?: (page: number) => void;
}

/** Tabela genérica e acessível com estados de carregamento, erro, vazio e paginação por servidor. */
export function DataTable<T>({
  columns, rows, rowKey, loading, error, onRetry, emptyTitle = "Nenhum registro encontrado.", emptyHint,
  caption, page = 1, pageSize = 50, total = 0, onPageChange,
}: DataTableProps<T>) {
  const pages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="table-card">
      {error && <ErrorBanner error={error} onRetry={onRetry} />}
      {loading && !rows && <Spinner />}
      {rows && rows.length === 0 && !loading && !error && <EmptyState title={emptyTitle} hint={emptyHint} />}
      {rows && rows.length > 0 && (
        <div className="table-scroll" aria-busy={loading ? "true" : "false"}>
          <table>
            <caption className="sr-only">{caption}</caption>
            <thead>
              <tr>
                {columns.map((column) => (
                  <th key={column.key} scope="col" className={column.align === "right" ? "num" : undefined}>
                    {column.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={rowKey(row)}>
                  {columns.map((column) => (
                    <td key={column.key} className={column.align === "right" ? "num" : undefined}>
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {onPageChange && total > 0 && (
        <nav className="pager" aria-label="Paginação">
          <span>
            Página {page} de {pages} · {total} {total === 1 ? "registro" : "registros"}
          </span>
          <div>
            <button type="button" className="btn btn--ghost" disabled={page <= 1 || loading} onClick={() => onPageChange(page - 1)}>
              Anterior
            </button>
            <button type="button" className="btn btn--ghost" disabled={page >= pages || loading} onClick={() => onPageChange(page + 1)}>
              Próxima
            </button>
          </div>
        </nav>
      )}
    </div>
  );
}
