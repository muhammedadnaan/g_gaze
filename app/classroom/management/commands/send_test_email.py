from django.core.management.base import BaseCommand, CommandError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.conf import settings

class Command(BaseCommand):
    help='Send a test message to an address you control, using your configured email provider.'
    def add_arguments(self, parser):
        parser.add_argument('--to', required=True)
    def handle(self, *args, **options):
        try:
            validate_email(options['to'])
            sent=send_mail('G-Gaze email connection test','Your G-Gaze email configuration can send messages.',settings.DEFAULT_FROM_EMAIL,[options['to']],fail_silently=False)
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        label='Printed only (console backend)' if settings.EMAIL_BACKEND.endswith('console.EmailBackend') else 'Accepted by the mail backend; check your inbox and spam folder'
        self.stdout.write(f'{label}. Messages: {sent}')
