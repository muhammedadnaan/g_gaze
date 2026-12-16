"""Exercise real identity comparisons through final attendance with controlled pose and time."""
import base64
import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.utils import timezone

from . import vision
from .models import Admission, Attendance, Connection, IdentityCheck
from .tests import fixtures


@skipUnless(os.getenv('GAZE_VISION_FIXTURES'), 'Requires the licensed model and public test portraits')
class FaceToRegisterTests(TestCase):
    def test_real_comparisons_controlled_motion_to_private_history(self):
        users, _, room = fixtures()
        student = users['student']
        start = timezone.now()
        room.started_at = start
        room.status = 'started'
        room.save()
        room.roster.add(student)
        admission = Admission.objects.create(session=room, student=student, state='admitted')
        Connection.objects.create(admission=admission, opened=start,
                                  seen=start+timedelta(seconds=9), closed=True)
        folder = Path(os.environ['GAZE_VISION_FIXTURES'])
        raw = (folder/'astronaut.png').read_bytes()
        other = (folder/'grace_hopper.jpg').read_bytes()
        self.client.force_login(student)
        base = f'/meet/{room.pk}/'
        real_verify = vision.verify_face

        def controlled_pose(*args):
            result = real_verify(*args)
            # Only replace motion in this isolated test. Identity scores come from ONNX.
            result['motion'] = [.12 if second >= 5 else 0., 0., None]
            return result

        with tempfile.TemporaryDirectory() as temp, override_settings(MEDIA_ROOT=temp):
            student.profile.photo.save('ref.png', ContentFile(raw))
            for second in range(10):
                data = other if second == 2 else raw
                cache.delete(f'face-{room.pk}-{student.pk}')
                with patch('classroom.views.timezone.now',return_value=start+timedelta(seconds=second)), \
                     patch.object(vision,'verify_face',side_effect=controlled_pose):
                    response = self.client.post(base+'verify-face/',
                        json.dumps({'frame':base64.b64encode(data).decode()}),content_type='application/json')
                self.assertEqual(response.json()['complete'],second >= 8)
                if second == 2:
                    self.assertEqual(IdentityCheck.objects.get().code,'not_matched')
                self.assertFalse(Attendance.objects.exists())
        self.client.force_login(users['teacher'])
        self.assertEqual(self.client.get(base+'state/').json()['identity'][0]['message'],'Verified')
        with patch('classroom.views.timezone.now',return_value=start+timedelta(seconds=10)):
            self.assertEqual(self.client.post(base+'end/').status_code,200)
        self.assertEqual(Attendance.objects.get().method,'face-duration')
        report = f'/class-report/{room.pk}/'
        self.assertContains(self.client.get(report),'Present')
        self.assertEqual(self.client.get('/reports/1/').context['rows'][0]['percentage'],100)
        self.client.force_login(student)
        self.assertContains(self.client.get('/'),'Present')
        self.assertEqual(self.client.get(report).status_code,403)
