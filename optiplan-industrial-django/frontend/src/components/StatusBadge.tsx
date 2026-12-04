export type BadgeTone = "ok" | "warn" | "danger" | "info" | "neutral";

export function StatusBadge({ tone = "neutral", children }: { tone?: BadgeTone; children: React.ReactNode }) {
  return <span className={`badge badge--${tone}`}>{children}</span>;
}

const RUN_STATUS: Record<string, { label: string; tone: BadgeTone }> = {
  pending: { label: "Pendente", tone: "neutral" },
  running: { label: "Executando", tone: "info" },
  completed: { label: "Concluído", tone: "ok" },
  partial: { label: "Parcial", tone: "warn" },
  failed: { label: "Falhou", tone: "danger" },
};

export function runStatusLabel(status: string): string {
  return RUN_STATUS[status]?.label ?? status;
}

export function RunStatusBadge({ status }: { status: string }) {
  const entry = RUN_STATUS[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge tone={entry.tone}>{entry.label}</StatusBadge>;
}
