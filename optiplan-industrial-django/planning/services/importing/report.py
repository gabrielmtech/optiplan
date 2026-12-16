"""Relatório de análise/importação: toda linha lida tem um destino registrado (nada some em silêncio)."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

# ações possíveis sobre um registro
IMPORTED, WARNING, IGNORED, WITHHELD, DUPLICATE, INFO = "importavel", "importavel_com_alerta", "ignorado", "retido_para_analise", "duplicidade_registrada", "informativo"


@dataclass
class Issue:
    severity: str                  # info | warning | error
    code: str
    sheet: str
    row: Optional[int]             # número da linha na planilha (1-based, como no Excel)
    field: str
    value: Any
    message: str
    key: str = ""                  # código do produto / nome do equipamento etc.
    action: str = INFO
    details: dict = field(default_factory=dict)


@dataclass
class ImportReport:
    file_name: str = ""
    file_sha256: str = ""
    issues: list = field(default_factory=list)
    counts: dict = field(default_factory=lambda: defaultdict(Counter))   # entidade -> contador

    def add(self, severity, code, sheet, row, field_, value, message, key="", action=INFO, **details):
        self.issues.append(Issue(severity, code, sheet, row, field_, value, message, key, action, details))

    def count(self, entity: str, what: str, n: int = 1) -> None:
        self.counts[entity][what] += n

    def by_code(self) -> dict:
        return dict(Counter(i.code for i in self.issues))

    def by_severity(self) -> dict:
        return dict(Counter(i.severity for i in self.issues))

    def to_dict(self) -> dict:
        return {"arquivo": self.file_name, "sha256": self.file_sha256, "contagens": {k: dict(v) for k, v in self.counts.items()},
                "ocorrencias_por_codigo": self.by_code(), "ocorrencias_por_severidade": self.by_severity(), "ocorrencias": [asdict(i) for i in self.issues]}


def render_markdown(report: ImportReport, extra: dict | None = None, per_code: int = 6) -> str:
    L = [f"# Relatório de análise — {report.file_name}", "", f"SHA-256 do arquivo: `{report.file_sha256}`", ""]
    L += ["## Contagens por entidade", "| Entidade | Situação | Quantidade |", "|---|---|---|"]
    for ent, c in report.counts.items():
        for k, v in c.items():
            L.append(f"| {ent} | {k} | {v} |")
    if extra:
        L += ["", "## Conciliação (nenhuma linha some)"] + [f"- {k}: {v}" for k, v in extra.items()]
    L += ["", f"## Ocorrências ({len(report.issues)}): por código"] + [f"- `{c}`: {n}" for c, n in sorted(report.by_code().items(), key=lambda t: -t[1])]
    byc = defaultdict(list)
    for i in report.issues:
        byc[i.code].append(i)
    L += ["", "## Exemplos (aba · linha · campo · chave · ação)"]
    for code, items in sorted(byc.items(), key=lambda t: -len(t[1])):
        L.append(f"### {code} ({len(items)})")
        for i in items[:per_code]:
            L.append(f"- [{i.severity}] {i.sheet} · linha {i.row} · {i.field} · `{i.key}` · **{i.action}** — {i.message}")
        if len(items) > per_code:
            L.append(f"- … e mais {len(items) - per_code} no JSON.")
    return "\n".join(L)
