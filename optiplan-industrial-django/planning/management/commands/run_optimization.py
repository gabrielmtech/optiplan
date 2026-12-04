from django.core.management.base import BaseCommand, CommandError
from planning.models import OptimizationRun
from planning.services.optimizer import execute_run

class Command(BaseCommand):
    help = "Executa uma execução de otimização já cadastrada."
    def add_arguments(self, parser):
        parser.add_argument("run_id", type=int)
    def handle(self, *args, **options):
        try:
            run = OptimizationRun.objects.get(pk=options["run_id"])
        except OptimizationRun.DoesNotExist:
            raise CommandError("Execução não encontrada.")
        run = execute_run(run)
        self.stdout.write(self.style.SUCCESS(f"Execução {run.pk}: {run.status}"))
        if run.error_message:
            self.stdout.write(self.style.ERROR(run.error_message))
        if run.warnings:
            for warning in run.warnings:
                self.stdout.write(self.style.WARNING(warning))
