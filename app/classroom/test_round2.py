from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from .tests import fixtures
from .models import Connection, Admission, Attendance, IdentityCheck
from .participation import duration, finalize
from .hold import observe


class RoundTwoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users,_,cls.room=fixtures()
        cls.start=timezone.now()-timedelta(seconds=100)
        cls.users['student'].date_joined = cls.start - timedelta(days=1)
        cls.users['student'].save(update_fields=['date_joined'])
        cls.room.started_at=cls.start
        cls.room.status='ended'
        cls.room.ended_at=cls.start+timedelta(seconds=100)
        cls.room.save()
        cls.student=cls.users['student']
        cls.a=Admission.objects.create(student=cls.student,session=cls.room,state='admitted')
        cls.url=f'/class-report/{cls.room.pk}/approve/{cls.student.pk}/'

    def interval(self, start, end):
        Connection.objects.create(admission=self.a, opened=self.start+timedelta(seconds=start),
            seen=self.start+timedelta(seconds=end),closed=True)

    def test_overlap_reconnect_threshold(self):
        self.interval(0,30)
        self.interval(10,40)
        self.interval(80,100)
        self.assertEqual(duration(self.room,self.a,timezone.now()),(60,100))
        finalize(self.room)
        self.assertFalse(Attendance.objects.exists())
        IdentityCheck.objects.create(session=self.room,student=self.student,code='verified',sample_at=self.start+timedelta(seconds=10))
        self.room.minimum_percent=61
        finalize(self.room)
        self.assertFalse(Attendance.objects.exists())
        self.room.minimum_percent=60
        finalize(self.room)
        finalize(self.room)
        self.assertEqual(Attendance.objects.count(),1)

    def test_owner_approval(self):
        for role,status in [('student',403),('other_teacher',404),('teacher',400)]:
            self.client.force_login(self.users[role])
            self.assertEqual(self.client.post(self.url,{'reason':' '}).status_code,status)
        self.assertEqual(self.client.post(self.url,{'reason':'Camera failed'}).status_code,302)
        self.client.post(self.url,{'reason':'Changed'})
        row=Attendance.objects.get()
        self.assertEqual(row.reason,'Changed')
        self.assertEqual(row.approved_by,self.users['teacher'])
        self.assertContains(self.client.get(f'/class-report/{self.room.pk}/'),'Changed')

    def test_edit_without_admission(self):
        self.a.delete()
        self.client.force_login(self.users['teacher'])
        self.room.status='started'
        self.room.ended_at=None
        self.room.save()
        self.assertEqual(self.client.post(self.url,{'reason':'In room'}).status_code,302)
        self.assertContains(self.client.get(f'/class-report/{self.room.pk}/'),'In room')
        self.room.status='ended'
        self.room.ended_at=timezone.now()
        self.room.save()
        self.assertEqual(self.client.post(self.url,{'mark':'absent','reason':'Correction'}).status_code,302)
        self.assertFalse(self.client.get(f'/class-report/{self.room.pk}/').context['students'][0].present)
        self.assertEqual(Attendance.objects.get().method,'manual-absent')
        self.client.post(self.url,{'mark':'present','reason':'Confirmed'})
        self.assertEqual(Attendance.objects.get().method,'manual')

    def test_motion(self):
        state={}
        for eyes in [.3,.3,.1]:
            state=observe(state,[0,0,eyes])
            self.assertFalse(state.get('evidence'))
        self.assertTrue(observe(state,[0,0,.3])['evidence'])

    def test_live_end_finalizes_threshold_and_preserves_history(self):
        from unittest.mock import patch
        self.room.status='started'
        self.room.ended_at=None
        self.room.save()
        self.interval(0,60)
        IdentityCheck.objects.create(session=self.room,student=self.student,code='verified',sample_at=self.start+timedelta(seconds=10))
        self.client.force_login(self.users['teacher'])
        self.assertEqual(self.client.get('/reports/1/').context['rows'][0]['total'],0)
        with patch('classroom.views.timezone.now',return_value=self.start+timedelta(seconds=100)):
            self.assertEqual(self.client.post(f'/meet/{self.room.pk}/end/').status_code,200)
        self.assertEqual(Attendance.objects.get().method,'face-duration')
        self.assertEqual(self.client.get('/reports/1/').context['rows'][0]['percentage'],100)

    def test_schedule_threshold(self):
        from .forms import ScheduleForm
        data=dict(title='Data',scheduled_at=timezone.now()+timedelta(days=1))
        for n in [None,0,75,101]:
            f=ScheduleForm(dict(data,minimum_percent=n))
            self.assertTrue(f.is_valid(),f.errors)
            self.assertNotIn('minimum_percent',f.fields)
            self.assertEqual(f.save(commit=False).minimum_percent,60)

    def test_silent_connection_gap(self):
        from unittest.mock import patch
        from .participation import touch
        self.room.status='started'
        self.room.ended_at=None
        self.room.save()
        for offset in (0,5,85,90):
            with patch('classroom.participation.timezone.now',return_value=self.start+timedelta(seconds=offset)):
                touch(self.room.pk,self.student.pk,'peer',closing=offset==90)
        self.assertEqual(duration(self.room,self.a,self.start+timedelta(seconds=100)),(10,100))

    def test_edit_preserves_existing_threshold(self):
        from .forms import ScheduleForm
        self.room.minimum_percent=75
        self.room.save(update_fields=['minimum_percent'])
        form=ScheduleForm(dict(title='Updated',scheduled_at=timezone.now()+timedelta(days=1),minimum_percent=1),instance=self.room)
        self.assertTrue(form.is_valid(),form.errors)
        self.assertNotIn('minimum_percent',form.fields)
        self.assertEqual(form.save().minimum_percent,75)
