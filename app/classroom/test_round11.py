from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from .tests import fixtures
from .models import Admission, Attendance, Connection
from .participation import touch, pause, duration

class Round11Tests(TestCase):
    def setUp(self):
        self.users, self.subject, self.room = fixtures()
        self.start = timezone.now()
        self.room.status = 'started'
        self.room.started_at = self.start
        self.room.save()
        self.student = self.users['student']
        self.a = Admission.objects.create(session=self.room, student=self.student, state='admitted')

    def beat(self, seconds, closing=False):
        with patch('classroom.participation.timezone.now', return_value=self.start+timedelta(seconds=seconds)):
            touch(self.room.pk,self.student.pk,'peer',closing=closing)

    def test_pause_resume(self):
        self.beat(0)
        self.beat(5)
        pause(self.room.pk,self.student.pk,'peer')
        self.beat(10)
        self.beat(15)
        pause(self.room.pk,self.student.pk,'peer')
        self.assertEqual(duration(self.room,self.a,self.start+timedelta(seconds=20)),(10,20))

    def test_stale_close(self):
        self.beat(0)
        self.beat(5)
        self.beat(30,closing=True)
        self.assertEqual(duration(self.room,self.a,self.start+timedelta(seconds=40)),(5,40))

    def test_close_without_presence(self):
        self.beat(5,closing=True)
        self.assertFalse(Connection.objects.filter(admission=self.a).exists())

    def test_report_excludes_nonroster_marks(self):
        self.room.status='ended'
        self.room.ended_at=self.start+timedelta(seconds=60)
        self.room.save()
        self.room.roster.remove(self.student)
        Attendance.objects.create(session=self.room,student=self.student,confidence=0,method='manual')
        self.client.force_login(self.users['teacher'])
        response=self.client.get('/reports/1/')
        row=next(r for r in response.context['rows'] if r['name']==(self.student.first_name or self.student.username))
        self.assertEqual((row['attended'],row['total'],row['percentage']),(0,0,None))
