import { BookOpen, ShieldCheck } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { Notice } from "../components/Feedback";

export function AdminPage() {
  return (
    <>
      <PageHeader title="Administração" subtitle="Gestão de dados e documentação técnica." />
      <section className="link-grid">
        <a className="link-card" href="/admin/">
          <ShieldCheck size={22} aria-hidden="true" />
          <strong>Django Admin</strong>
          <span>Cadastro e edição de produtos, equipamentos, rotas, OEE, demandas e usuários.</span>
        </a>
        <a className="link-card" href="/api/docs/" target="_blank" rel="noreferrer">
          <BookOpen size={22} aria-hidden="true" />
          <strong>Documentação da API</strong>
          <span>Swagger (OpenAPI) com todos os endpoints. Requer sessão ativa.</span>
        </a>
      </section>
      <Notice title="Ainda não implementado.">
        Perfis e permissões por função, trilha de auditoria e gestão de usuários por esta interface estão previstos para a Etapa 2B.
      </Notice>
    </>
  );
}
