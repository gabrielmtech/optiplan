import { HardHat } from "lucide-react";
import type { AreaDefinition } from "../navigation/areas";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";

/** Tela honesta para áreas sem funcionalidade: explica o plano e deixa claro que nada aqui está implementado. */
export function AreaPlaceholderPage({ area }: { area: AreaDefinition }) {
  return (
    <>
      <PageHeader title={area.label} subtitle={area.summary} actions={<StatusBadge tone="warn">Em construção</StatusBadge>} />
      <section className="panel construction" aria-labelledby="construcao">
        <HardHat size={28} aria-hidden="true" />
        <div>
          <h2 id="construcao">Esta área ainda não possui funcionalidades implementadas.</h2>
          <p className="muted">Nenhuma informação desta tela representa dados reais ou resultados do sistema.</p>
          {area.apiNote && <p>{area.apiNote}</p>}
        </div>
      </section>
      <section className="panel">
        <h2>Previsto para esta área</h2>
        <ul className="plain-list">
          {area.planned.map((item) => <li key={item}>{item}</li>)}
        </ul>
        {area.dependsOn && <p className="muted small"><strong>Pré-requisito:</strong> {area.dependsOn}</p>}
      </section>
    </>
  );
}
