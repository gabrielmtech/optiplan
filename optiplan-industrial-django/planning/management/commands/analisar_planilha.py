import json
import os

from django.core.management.base import BaseCommand, CommandError

from planning.services.importing.analysis import analyze_workbook
from planning.services.importing.report import render_markdown


class Command(BaseCommand):
    help = "Analisa uma planilha industrial SEM acessar o banco: mostra o que seria importado, retido ou ignorado. Somente leitura."

    def add_arguments(self, parser):
        parser.add_argument("arquivo")
        parser.add_argument("--json", help="grava o relatório completo em JSON (não sobrescreve arquivos existentes)")
        parser.add_argument("--md", help="grava o relatório em Markdown (não sobrescreve arquivos existentes)")

    def handle(self, *args, **opts):
        if not os.path.exists(opts["arquivo"]):
            raise CommandError(f"Arquivo não encontrado: {opts['arquivo']}")
        res = analyze_workbook(opts["arquivo"])
        rep = res.report
        for ent, c in rep.counts.items():
            self.stdout.write(f"[{ent}] " + ", ".join(f"{k}={v}" for k, v in c.items()))
        self.stdout.write("conciliação: " + json.dumps(res.reconciliation, ensure_ascii=False))
        self.stdout.write(f"ocorrências: {len(rep.issues)} {rep.by_severity()}")
        if res.fatal:
            self.stdout.write(self.style.ERROR("ESTRUTURA INVÁLIDA: " + " | ".join(res.fatal)))
        if opts["json"]:
            with open(opts["json"], "x", encoding="utf-8") as f:
                json.dump({**rep.to_dict(), "abas": res.sheets, "conciliacao": res.reconciliation}, f, ensure_ascii=False, indent=2, default=str)
        if opts["md"]:
            with open(opts["md"], "x", encoding="utf-8") as f:
                f.write(render_markdown(rep, {k: v for k, v in res.reconciliation.items()}))
