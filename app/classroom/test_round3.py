from datetime import timedelta
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.utils import timezone
from .tests import fixtures
from .models import Profile,Subject,Admission,Session,Notification,Attendance,batch_year
from .services import queue_notifications
from .participation import expire


@override_settings(EMAIL_AUTOSEND=False)
class CohortTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users,cls.subject,cls.room=fixtures()
        cls.owner=cls.users['teacher']
        cls.path=f'/meet/{cls.room.pk}/'

    def student(self,year):
        user=User.objects.create_user('newcomer',first_name='New student')
        Profile.objects.create(user=user,role='student',department='MCA',semester=1,admission_year=year)
        return user

    def test_learning_only_then_eligible(self):
        self.client.force_login(self.owner)
        self.client.post(self.path+'start/')
        late=self.student(batch_year())
        self.client.force_login(late)
        self.assertContains(self.client.get(self.path),'Introduction')
        self.assertTrue(self.client.get(self.path+'state/').json()['observer'])
        Admission.objects.create(session=self.room,student=late,state='admitted')
        self.assertTrue(self.client.post(self.path+'verify-face/').json()['observer'])
        self.client.force_login(self.owner)
        self.client.post(self.path+'end/')
        url=f'/class-report/{self.room.pk}/'
        self.assertNotContains(self.client.get(url),'New student')
        self.assertEqual(self.client.post(url+f'approve/{late.pk}/',{'reason':'test'}).status_code,404)
        next_room=Session.objects.create(subject=self.subject,title='Next lesson',scheduled_at=timezone.now())
        for action in ['start','end']:
            self.client.post(f'/meet/{next_room.pk}/{action}/')
        totals={row['name']:row['total'] for row in self.client.get('/reports/1/').context['rows']}
        self.assertEqual(totals['New student'],1)
        self.assertEqual(totals['student'],2)
        self.client.force_login(late)
        page=self.client.get('/')
        self.assertNotContains(page,'Introduction')
        self.assertContains(page,'Next lesson')
        self.assertContains(page,'Absent',count=1)

    def test_year_isolation(self):
        year=batch_year()-1
        other=self.student(year)
        self.client.force_login(self.owner)
        self.client.post(f'/semester/1/?year={year}',{'name':self.subject.name})
        self.assertEqual(Subject.objects.filter(name=self.subject.name).count(),2)
        queue_notifications(self.room,'scheduled')
        self.assertFalse(Notification.objects.filter(user=other).exists())
        self.assertNotContains(self.client.get('/reports/1/'),'New student')
        self.assertContains(self.client.get(f'/reports/1/?year={year}'),'New student')
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.path).status_code,403)
        self.assertNotContains(self.client.get('/'),'Introduction')

    def test_timeout_excludes_recovery(self):
        now=timezone.now()
        self.room.status='started'
        self.room.started_at=now-timedelta(minutes=70)
        self.room.host_seen_at=now-timedelta(minutes=30)
        self.room.save()
        expire(self.room.pk,now-timedelta(minutes=30,seconds=1))
        self.room.refresh_from_db()
        self.assertEqual(self.room.status,'started')
        expire(self.room.pk,now-timedelta(minutes=30))
        self.room.refresh_from_db()
        self.assertEqual(self.room.status,'ended')
        self.assertEqual(self.room.ended_at-self.room.started_at,timedelta(minutes=40))

    def test_end_timestamp_wins(self):
        self.room.status='started'
        self.room.ended_at=timezone.now()
        self.room.save()
        self.client.force_login(self.owner)
        self.assertNotContains(self.client.get(f'/subject/{self.subject.pk}/'),'Rejoin classroom')
        self.assertEqual(self.client.get(self.path).status_code,302)
        self.assertEqual(self.client.post(self.path+'heartbeat/').status_code,409)
