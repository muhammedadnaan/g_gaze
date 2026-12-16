import hashlib
import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help='Check bundled vision files and configuration without exposing credentials.'
    def handle(self,*args,**options):
        root=Path(settings.BASE_DIR);errors=[]
        manifest=json.loads((root/'ASSET_CHECKSUMS.json').read_text())
        for name,expected in manifest.items():
            file=root/name
            if not file.exists() or hashlib.sha256(file.read_bytes()).hexdigest()!=expected:errors.append(name)
        if errors:raise CommandError('Missing or damaged assets: '+', '.join(errors)+'. Extract the complete project ZIP again.')
        from classroom.face_demo import _load
        _load();self.stdout.write(self.style.SUCCESS('Face models, hand model, and browser runtime: OK'))
        self.stdout.write('Email backend: '+settings.EMAIL_BACKEND)
        if settings.EMAIL_BACKEND.endswith('smtp.EmailBackend'):
            self.stdout.write('SMTP credentials: '+('configured' if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD else 'MISSING'))
            self.stdout.write('Sender: '+('configured' if settings.DEFAULT_FROM_EMAIL and not settings.DEFAULT_FROM_EMAIL.endswith('@localhost') else 'MISSING'))
        else:self.stdout.write('Emails are simulated; configure SMTP for real delivery.')
        self.stdout.write('Public classroom URL: '+settings.PUBLIC_BASE_URL)
        self.stdout.write('Compatibility transport: '+('enabled' if settings.RELAY_ENABLED else 'disabled'))
