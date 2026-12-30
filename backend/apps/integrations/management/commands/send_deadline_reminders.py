from django.core.management.base import BaseCommand
from apps.integrations.smtp_service import send_deadline_reminders


class Command(BaseCommand):
    help = (
        "Wysyła zbiorcze powiadomienia e-mail (HTML) o wygasających i wygasłych dostępach, "
        "otwartych przeglądach okresowych oraz kontach nieaktywnych z uprawnieniami."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Tylko wylicza odbiorców i liczbę pozycji bez wysyłki wiadomości e-mail.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options.get("dry_run"))
        result = send_deadline_reminders(dry_run=dry_run)
        prefix = "[DRY-RUN] " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}Data: {result['date']} | "
                f"Zaktualizowane statusy: {result['status_refreshed_count']} | "
                f"Odbiorcy: {result['recipients_count']} | "
                f"Wysłane: {result['sent_count']} | "
                f"Błędy: {result['error_count']}"
            )
        )
        for rec in result["recipients"]:
            self.stdout.write(
                f"  - {rec['email']}: wygasłe={rec['expired']}, "
                f"nieaktywne={rec['inactive']}, przeglądy={rec['reviews']}, "
                f"wygasające={rec['expiring']}"
            )
