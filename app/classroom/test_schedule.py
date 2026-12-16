from datetime import timedelta
from unittest.mock import patch
from django.core import mail
from django.test import TestCase,override_settings
from django.utils import timezone
from .services import deliver_pending
from .models import Session,EmailDelivery,Subject
from .tests import fixtures


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',EMAIL_AUTOSEND=False)
class ScheduleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users,cls.subject,cls.other=fixtures()

    def setUp(self):
        self.client.force_login(self.users['teacher'])
        self.page=f'/subject/{self.subject.pk}/'
        self.start=timezone.now().replace(second=0,microsecond=0)
        self.data={'title':'Draft lesson','scheduled_at':(self.start+timedelta(days=1)).isoformat(),'minimum_percent':60}
        with self.at(0):
            self.assertEqual(self.client.post(self.page,self.data).status_code,302)
        self.room=Session.objects.get(title='Draft lesson')
        self.edit=f'/class/{self.room.pk}/edit/'
        self.cancel=f'/class/{self.room.pk}/cancel/'
        self.meet=f'/meet/{self.room.pk}/'

    def at(self,seconds):
        return patch('django.utils.timezone.now',return_value=self.start+timedelta(seconds=seconds))

    def test_window(self):
        self.assertEqual(self.room.invitation_due,self.start+timedelta(seconds=10))
        with self.at(5):
            self.client.post(self.edit,dict(self.data,title='Revised lesson'))
            self.client.post(self.page+'rename/',{'name':'Data science'})
        with self.at(9):
            self.client.post(self.edit,dict(self.data,title='Final lesson'))
            deliver_pending()
            self.assertFalse(mail.outbox)
        with self.at(10):
            deliver_pending()
            deliver_pending()
        self.assertEqual(len(mail.outbox),1)
        message=mail.outbox[0]
        self.assertEqual(message.to,['student@example.com'])
        self.assertIn('Final lesson',message.subject)
        self.assertIn('Data science',message.body)
        self.assertNotIn('Draft lesson',message.body)
        self.assertIn('New class',message.subject)

    def test_rename_after_delivery_is_silent(self):
        with self.at(180):
            deliver_pending()
        with self.at(181):
            self.client.post(self.page+'rename/',{'name':'New name'})
            deliver_pending()
            self.assertEqual(len(mail.outbox),1)
            self.assertEqual(Subject.objects.get(pk=self.subject.pk).name,'New name')

    def test_late_edit(self):
        with self.at(180):
            deliver_pending()
        with self.at(181):
            changed=dict(self.data,scheduled_at=(self.start+timedelta(days=2)).isoformat())
            self.client.post(self.edit,changed)
            self.client.post(self.edit,changed)
            deliver_pending()
            self.assertEqual(len(mail.outbox),2)
            self.assertIn('rescheduled',mail.outbox[-1].subject)
            self.client.post(self.cancel)
            deliver_pending()
            self.assertEqual(len(mail.outbox),3)
            self.assertIn('cancelled',mail.outbox[-1].subject)

    def test_cancel_before_invite(self):
        with self.at(10):
            self.assertEqual(self.client.post(self.cancel).status_code,302)
            self.assertEqual(self.client.post(self.cancel).status_code,404)
        with self.at(181):
            deliver_pending()
        self.assertEqual(len(mail.outbox),1)
        self.assertNotIn('/meet/',mail.outbox[0].body)
        self.assertNotIn('/meet/',mail.outbox[0].alternatives[0].content)
        self.assertEqual(self.client.get(self.edit).status_code,404)
        self.assertEqual(self.client.get(self.meet).status_code,302)
        self.assertEqual(self.client.post(self.meet+'start/').status_code,409)
        self.client.force_login(self.users['student'])
        self.assertNotContains(self.client.get('/'),'Draft lesson')

    def test_early_start(self):
        with self.at(55):
            self.client.post(self.meet+'start/')
        with self.at(190):
            deliver_pending()
        self.assertEqual(len(mail.outbox),1)
        self.assertIn('live',mail.outbox[0].subject)
        self.assertEqual(self.client.post(self.cancel).status_code,404)
        self.assertEqual(self.client.post(self.edit,self.data).status_code,404)

    def test_owner_only(self):
        for who,status in [('student',403),('other_teacher',404)]:
            self.client.force_login(self.users[who])
            for path in [self.page+'rename/', self.edit,self.cancel]:
                self.assertEqual(self.client.post(path,self.data).status_code,status)
        self.assertEqual(Session.objects.get(pk=self.room.pk).status,'scheduled')

    def test_late_worker(self):
        with self.at(184):
            self.client.post(self.edit,dict(self.data,scheduled_at=(self.start+timedelta(days=3)).isoformat()))
            deliver_pending()
        self.assertEqual(len(mail.outbox),1)
        self.assertIn('rescheduled',mail.outbox[0].subject)

    def test_subject_removal(self):
        self.client.post(self.page+'delete/')
        deliver_pending()
        self.assertEqual(Session.objects.filter(status='cancelled').count(),2)
        self.assertEqual(len(mail.outbox),2)
        self.assertTrue(all('cancelled' in item.subject for item in mail.outbox))
