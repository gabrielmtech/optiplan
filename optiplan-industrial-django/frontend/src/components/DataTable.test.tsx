import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DataTable, type Column } from "./DataTable";

interface Row { id: number; name: string }
const columns: Column<Row>[] = [{ key: "name", header: "Nome", render: (r) => r.name }];
const base = { columns, rowKey: (r: Row) => r.id, caption: "Teste" };

describe("DataTable", () => {
  it("mostra carregando, depois as linhas", () => {
    const { rerender } = render(<DataTable<Row> {...base} rows={null} loading />);
    expect(screen.getByRole("status")).toHaveTextContent(/carregando/i);
    rerender(<DataTable<Row> {...base} rows={[{ id: 1, name: "Alfa" }]} />);
    expect(screen.getByRole("columnheader", { name: "Nome" })).toBeInTheDocument();
    expect(screen.getByText("Alfa")).toBeInTheDocument();
  });

  it("mostra estado vazio com dica", () => {
    render(<DataTable<Row> {...base} rows={[]} emptyTitle="Nada aqui." emptyHint="Cadastre algo." />);
    expect(screen.getByText("Nada aqui.")).toBeInTheDocument();
    expect(screen.getByText("Cadastre algo.")).toBeInTheDocument();
  });

  it("mostra erro e permite tentar de novo", async () => {
    const retry = vi.fn();
    render(<DataTable<Row> {...base} rows={null} error={new Error("Falhou")} onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Falhou");
    await userEvent.click(screen.getByRole("button", { name: /tentar novamente/i }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("pagina: informa total e dispara troca de página", async () => {
    const onPageChange = vi.fn();
    render(<DataTable<Row> {...base} rows={[{ id: 1, name: "A" }]} page={2} pageSize={10} total={35} onPageChange={onPageChange} />);
    expect(screen.getByText(/Página 2 de 4 · 35 registros/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Próxima" }));
    expect(onPageChange).toHaveBeenCalledWith(3);
    await userEvent.click(screen.getByRole("button", { name: "Anterior" }));
    expect(onPageChange).toHaveBeenCalledWith(1);
  });

  it("desabilita Anterior na primeira página e Próxima na última", () => {
    const { rerender } = render(<DataTable<Row> {...base} rows={[{ id: 1, name: "A" }]} page={1} pageSize={10} total={10} onPageChange={() => {}} />);
    expect(screen.getByRole("button", { name: "Anterior" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Próxima" })).toBeDisabled();
    rerender(<DataTable<Row> {...base} rows={[{ id: 1, name: "A" }]} page={3} pageSize={10} total={25} onPageChange={() => {}} />);
    expect(screen.getByRole("button", { name: "Próxima" })).toBeDisabled();
  });
});
