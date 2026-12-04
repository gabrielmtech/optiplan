import { Link } from "react-router-dom";
import { PageHeader } from "../components/PageHeader";

export function NotFoundPage() {
  return (
    <>
      <PageHeader title="Página não encontrada" subtitle="O endereço informado não existe nesta aplicação." />
      <Link className="btn btn--primary" to="/visao-geral">Voltar à visão geral</Link>
    </>
  );
}
