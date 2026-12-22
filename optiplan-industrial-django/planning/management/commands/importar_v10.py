import json
from django.core.management.base import BaseCommand, CommandError
from planning.services.importing.importer_b2 import import_v10_workbook, preview_v10_workbook


class Command(BaseCommand):
    help = "Importa planilha estruturada V10 (Tabela6, Tabela212, Equipamentos__2, Tabela5, Rotas_Abertas)."

    def add_arguments(self, parser):
        parser.add_argument("arquivo", help="Caminho do arquivo .xlsm/.xlsx")
        parser.add_argument("--dry-run", action="store_true", help="Executa apenas pré-análise sem gravar no banco.")

    def handle(self, *args, **options):
        path = options["arquivo"]
        try:
            if options["dry_run"]:
                res = preview_v10_workbook(path)
                self.stdout.write(json.dumps(res["summary"], ensure_ascii=False, indent=2))
                return
            batch = import_v10_workbook(path)
            self.stdout.write(self.style.SUCCESS(
                f"Lote #{batch.id} concluído: {batch.products_created} produtos criados, "
                f"{batch.products_updated} atualizados, {batch.equipment_created} equipamentos, "
                f"{batch.routes_created} rotas, {batch.route_steps_created} etapas, "
                f"{batch.oee_created} OEEs, {batch.issues.count()} ocorrências."
            ))
        except Exception as exc:
            raise CommandError(f"Falha na importação V10: {exc}") from exc
