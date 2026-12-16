import time
from django.core.management.base import BaseCommand
from classroom.services import deliver_pending

class Command(BaseCommand):
    help='Send queued emails and retry failures. Releases scheduled invitations after their three-minute correction period.'
    def add_arguments(self, parser):
        parser.add_argument('--watch', action='store_true')
    def handle(self, *args, **options):
        from django.conf import settings
        from classroom.hub import reconcile
        next_cleanup=0
        while True:
            if options['watch']:
                from classroom.session_state import close_abandoned
                close_abandoned()
                if settings.LIVEKIT_URL and time.monotonic()>=next_cleanup:
                    reconcile()
                    next_cleanup=time.monotonic()+30
            for pk, state in deliver_pending():
                self.stdout.write(f'Delivery {pk}: {state}')
            if not options['watch']:
                return
            time.sleep(5)
