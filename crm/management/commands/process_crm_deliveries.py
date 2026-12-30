from django.core.management.base import BaseCommand

from crm.delivery import process_due_deliveries


class Command(BaseCommand):
    help = 'Отправляет в Битрикс24 заявки и заказы, которым подошёл срок повтора'

    def handle(self, *args, **options):
        processed = process_due_deliveries()
        self.stdout.write(f'Обработано записей: {processed}')
