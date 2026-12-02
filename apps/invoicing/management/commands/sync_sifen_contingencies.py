"""
Comando de gestión Django para procesar la cola de contingencia fiscal SIFEN (SCRUM-143).

Uso:
    python manage.py sync_sifen_contingencies
    python manage.py sync_sifen_contingencies --limit 50 --force
"""

from django.core.management.base import BaseCommand

from apps.invoicing.services import InvoiceContingencyService


class Command(BaseCommand):
    """Procesa facturas en estado CONTINGENCIA encoladas en InvoiceRetryQueue."""

    help = "Reintenta emitir/sincronizar facturas pendientes en la cola de contingencia SIFEN (SCRUM-143)."

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=20,
            help='Cantidad máxima de facturas a procesar en esta ejecución (default: 20).',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Ignora next_retry_at y procesa todas las entradas PENDIENTE inmediatamente.',
        )

    def handle(self, *args, **options):
        limit = max(1, int(options['limit']))
        force_due = bool(options['force'])
        stats = InvoiceContingencyService.process_retry_queue(
            limit=limit,
            force_due=force_due,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Contingencia SIFEN procesada — procesadas: {stats['processed']}, "
                f"sincronizadas: {stats['succeeded']}, fallidas: {stats['failed']}, "
                f"agotadas: {stats['exhausted']}."
            )
        )
