from datetime import timedelta
from django.core import mail
from django.test import TestCase,override_settings
from django.utils import timezone
from unittest.mock import patch
from .models import Admission, Attendance, Connection, IdentityCheck, Session
from .participation import expire, finalize, time_label
from .services import deliver_pending
from .tests import fixtures


@override_settings(EMAIL_AUTOSEND=False,EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RoundFive(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users,cls.subject,cls.room=fixtures()
        cls.student=cls.users['student']
        cls.now=timezone.now()
        cls.student.date_joined=cls.now-timedelta(days=1)
        cls.student.save()
        cls.page=f'/subject/{cls.subject.pk}/'
        cls.data=dict(title='Practice',scheduled_at=(cls.now+timedelta(days=2)).isoformat(),minimum_percent=60)

    def setUp(self):
        self.client.force_login(self.users['teacher'])

    def test_repeat_post_one_invitation(self):
        for _ in range(2):
            self.client.post(self.page,self.data)
        self.assertEqual(Session.objects.filter(title='Practice').count(),1)
        with patch('django.utils.timezone.now',return_value=self.now+timedelta(minutes=4)):
            deliver_pending()
        self.assertEqual(len(mail.outbox),1)

    def test_simultaneous_warning_and_duplicate_edit(self):
        self.client.post(self.page,self.data)
        result=self.client.post(self.page,dict(self.data,title='Different'),follow=True)
        self.assertContains(result,'starts at the same time')
        self.client.post(f'/class/{self.room.pk}/edit/',self.data)
        self.assertEqual(Session.objects.filter(title='Practice').count(),1)

    def prepare(self,seconds,sample):
        r=self.room
        r.status='started'
        r.started_at=self.now-timedelta(seconds=1000)
        r.host_seen_at=self.now
        r.save()
        admission=Admission.objects.create(session=r,student=self.student,state='admitted')
        Connection.objects.create(admission=admission,opened=r.started_at,seen=r.started_at+timedelta(seconds=seconds),closed=True)
        IdentityCheck.objects.create(session=r,student=self.student,code='verified',sample_at=sample)

    def test_near_cutoff_display(self):
        self.prepare(599.6,self.now)
        expire(self.room.pk,self.now)
        page=self.client.get(f'/class-report/{self.room.pk}/')
        self.assertContains(page,'59.96%')
        self.assertContains(page,'Below the 60% minimum')
        self.assertFalse(Attendance.objects.exists())
        self.assertIn('<60%',time_label(599.99999,1000,60))
        self.assertIn('1m 00.00s',time_label(59.9999,100,60))

    def test_exact_cutoff(self):
        self.prepare(600,self.now)
        expire(self.room.pk,self.now)
        self.assertTrue(Attendance.objects.exists())

    def test_late_sample(self):
        self.prepare(1500,self.now+timedelta(seconds=1))
        expire(self.room.pk,self.now)
        self.assertFalse(Attendance.objects.exists())
        self.assertContains(self.client.get(f'/class-report/{self.room.pk}/'),'Verified after class ended')

    def test_teacher_returns(self):
        self.prepare(1100,self.now+timedelta(seconds=50))
        with patch('django.utils.timezone.now',return_value=self.now+timedelta(seconds=100)):
            self.client.post(f'/meet/{self.room.pk}/heartbeat/')
            self.client.post(f'/meet/{self.room.pk}/end/')
        self.assertEqual(Attendance.objects.count(),1)
