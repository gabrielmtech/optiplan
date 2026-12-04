from django.core.management.base import BaseCommand, CommandError
from planning.services.importer import import_workbook

class Command(BaseCommand):
    help = "Importa Produtos, Rotas e Equipamentos da planilha oficial OptiPlan."

    def add_arguments(self, parser):
        parser.add_argument("arquivo", help="Caminho do arquivo .xlsx")

    def handle(self, *args, **options):
        path = options["arquivo"]
        try:
            batch = import_workbook(path)
        except Exception as exc:
            raise CommandError(f"Falha na importação: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(
            f"Importação concluída: {batch.products_created} produtos criados, "
            f"{batch.products_updated} atualizados, {batch.equipment_created} equipamentos criados, "
            f"{batch.routes_created} rotas e {batch.route_steps_created} etapas."
        ))
