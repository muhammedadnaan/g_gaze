from datetime import timedelta
from unittest.mock import patch
from io import StringIO
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.test import TestCase,TransactionTestCase,override_settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core import mail
from django.db import IntegrityError,transaction
from django.utils import timezone
from .models import *
from .forms import RegistrationForm
from .services import queue_notifications
from .consumers import MeetingConsumer

def fixtures():
    users={}
    for name,role,dep,sem in [('teacher','teacher','MCA',None),('other_teacher','teacher','MCA',None),('mba_teacher','teacher','MBA',None),('student','student','MCA',1),('other_sem','student','MCA',2),('mba_student','student','MBA',1)]:
        u=User.objects.create_user(name,email=f'{name}@example.com',password='Classroom!Test42',first_name=name)
        Profile.objects.create(user=u,role=role,department=dep,semester=sem)
        users[name]=u
    sub=Subject.objects.create(name='Python',teacher=users['teacher'],department='MCA',semester=1)
    session=Session.objects.create(subject=sub,title='Introduction',scheduled_at=timezone.now()+timedelta(days=1))
    return users,sub,session

@override_settings(EMAIL_AUTOSEND=False)
class AccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):cls.users,cls.subject,cls.room=fixtures()
    def sign(self,name):self.client.force_login(self.users[name])
    def test_teacher_registration_has_no_student_fields(self):
        f=RegistrationForm(role='teacher');self.assertNotIn('semester',f.fields);self.assertNotIn('photo',f.fields)
    def test_student_registration_requires_photo_and_semester(self):
        f=RegistrationForm(role='student');self.assertTrue(f.fields['photo'].required);self.assertTrue(f.fields['semester'].required);self.assertNotIn('teacher_key',f.fields)
    @override_settings(TEACHER_KEYS={'MCA':'test-only-key'})
    def test_teacher_key_validation(self):
        data={'name':'New Teacher','email':'new@example.com','username':'newteacher','department':'MCA','teacher_key':'wrong','password1':'Classroom!Test42','password2':'Classroom!Test42'}
        f=RegistrationForm(data,role='teacher');self.assertFalse(f.is_valid());self.assertIn('teacher_key',f.errors)
        data['teacher_key']='test-only-key';f=RegistrationForm(data,role='teacher');self.assertTrue(f.is_valid(),f.errors);u=f.save();self.assertIsNone(u.profile.semester);self.assertFalse(u.profile.photo)
    def test_student_cannot_view_reports(self):
        self.sign('student');self.assertEqual(self.client.get('/reports/1/').status_code,403);self.assertEqual(self.client.get(f'/reports/1/subject/{self.subject.pk}/').status_code,403)
    def test_student_dashboard_has_no_attendance(self):
        self.sign('student');res=self.client.get('/');self.assertEqual(res.status_code,200);self.assertNotContains(res,'attendance',status_code=200)
    def test_teacher_dashboard_and_subject_views_render(self):
        self.sign('teacher')
        for path in ['/', '/semester/1/',f'/subject/{self.subject.pk}/','/reports/1/',f'/meet/{self.room.pk}/']:
            self.assertEqual(self.client.get(path).status_code,200,path)
    def test_other_teacher_cannot_manage_subject(self):
        self.sign('other_teacher');self.assertEqual(self.client.get(f'/subject/{self.subject.pk}/').status_code,404)
    def test_other_teacher_cannot_host_meeting(self):
        self.sign('other_teacher');self.assertEqual(self.client.get(f'/meet/{self.room.pk}/').status_code,403);self.assertEqual(self.client.post(f'/meet/{self.room.pk}/start/').status_code,404)
    def test_wrong_department_and_semester_cannot_join(self):
        for name in ['other_sem','mba_student']:
            self.sign(name)
            self.assertEqual(self.client.get(f'/meet/{self.room.pk}/').status_code,403)
            self.assertEqual(self.client.post(f'/meet/{self.room.pk}/request/').status_code,403)
    def test_cannot_request_before_start(self):
        self.sign('student');self.assertEqual(self.client.post(f'/meet/{self.room.pk}/request/').status_code,409)
    def test_admission_workflow_and_end(self):
        self.sign('teacher');self.assertEqual(self.client.post(f'/meet/{self.room.pk}/start/').status_code,200)
        self.sign('student');self.assertEqual(self.client.post(f'/meet/{self.room.pk}/request/').json()['state'],'pending')
        self.assertEqual(self.client.post(f'/meet/{self.room.pk}/decision/{self.users["student"].pk}/',{'state':'admitted'}).status_code,403)
        self.sign('teacher');self.assertEqual(self.client.post(f'/meet/{self.room.pk}/decision/{self.users["student"].pk}/',{'state':'admitted'}).status_code,200)
        self.assertEqual(self.client.post(f'/meet/{self.room.pk}/end/').status_code,200)
        self.assertEqual(self.client.post(f'/meet/{self.room.pk}/start/').status_code,409)
    def test_deny_cannot_reapply(self):
        self.room.status='started';self.room.save();Admission.objects.create(session=self.room,student=self.users['student'],state='denied')
        self.sign('student');self.assertEqual(self.client.post(f'/meet/{self.room.pk}/request/').status_code,403)
    def test_notifications_match_capsule_and_dedupe(self):
        queue_notifications(self.room,'scheduled');queue_notifications(self.room,'scheduled')
        self.assertEqual(Notification.objects.count(),2);self.assertEqual(EmailDelivery.objects.count(),1)
        self.assertTrue(Notification.objects.get(user=self.users['student']).direct)
        self.assertFalse(Notification.objects.get(user=self.users['other_sem']).direct)
        self.assertFalse(Notification.objects.filter(user=self.users['mba_student']).exists())
        queue_notifications(self.room,'started');self.assertEqual(EmailDelivery.objects.count(),2);self.assertEqual(Notification.objects.count(),3)
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_email_delivery_once(self):
        queue_notifications(self.room,'scheduled');call_command('send_notifications',stdout=StringIO());call_command('send_notifications',stdout=StringIO())
        self.assertEqual([email.to for email in mail.outbox], [['student@example.com']])
        self.assertIn('/meet/', mail.outbox[0].body)
    def test_failed_delivery_is_recorded(self):
        queue_notifications(self.room,'scheduled')
        with patch('classroom.services.EmailMultiAlternatives.send',side_effect=RuntimeError('offline')):call_command('send_notifications',stdout=StringIO())
        self.assertEqual(EmailDelivery.objects.filter(status='failed').count(),1)
    def test_attendance_uniqueness(self):
        Attendance.objects.create(session=self.room,student=self.users['student'],confidence=20)
        with self.assertRaises(IntegrityError),transaction.atomic():Attendance.objects.create(session=self.room,student=self.users['student'],confidence=20)
    def test_weighted_semester_report_excludes_scheduled(self):
        self.room.status='ended';self.room.save();Attendance.objects.create(session=self.room,student=self.users['student'],confidence=20)
        sub=Subject.objects.create(name='Data',teacher=self.users['other_teacher'],department='MCA',semester=1)
        for _ in range(3):Session.objects.create(subject=sub,title='Class',scheduled_at=timezone.now(),status='ended')
        Session.objects.create(subject=sub,title='Future',scheduled_at=timezone.now()+timedelta(days=1))
        self.sign('teacher');row=self.client.get('/reports/1/').context['rows'][0]
        self.assertEqual(row['total'],4);self.assertEqual(row['percentage'],25)
    def test_other_department_reports_not_exposed(self):
        self.sign('mba_teacher');self.assertEqual(self.client.get('/reports/1/').context['rows'][0]['name'],'mba_student')
    def test_student_cannot_create_subject(self):
        self.sign('student');self.assertEqual(self.client.post('/semester/1/',{'name':'Hack'}).status_code,403)
    def test_csrf_required_for_mutations(self):
        from django.test import Client
        client=Client(enforce_csrf_checks=True);client.force_login(self.users['teacher']);self.assertEqual(client.post(f'/meet/{self.room.pk}/start/').status_code,403)

class SocketTests(TransactionTestCase):
    def setUp(self):
        self.users,self.subject,self.room=fixtures();self.room.status='started';self.room.save()
    def communicator(self,name):
        c=WebsocketCommunicator(MeetingConsumer.as_asgi(),f'/ws/meet/{self.room.pk}/')
        c.scope['user']=self.users[name];c.scope['url_route']={'kwargs':{'room_id':self.room.pk}}
        return c
    def test_ended_socket_rejected(self):
        self.room.status='ended'
        self.room.ended_at=timezone.now()
        self.room.save()
        async def run():
            for name in ['teacher','student']:
                client=self.communicator(name)
                self.assertFalse((await client.connect())[0])
                await client.disconnect()
        async_to_sync(run)()

    def test_wrong_semester_socket_rejected(self):
        async def run():
            c=self.communicator('other_sem');connected,_=await c.connect();self.assertFalse(connected);await c.disconnect()
        async_to_sync(run)()
    def test_unadmitted_socket_cannot_signal(self):
        async def run():
            c=self.communicator('student');self.assertTrue((await c.connect())[0]);await c.receive_json_from();await c.send_json_to({'kind':'hello'});self.assertEqual((await c.receive_json_from())['kind'],'blocked');await c.disconnect()
        async_to_sync(run)()
    def test_signaling_and_drawing_permissions(self):
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted')
        async def run():
            h=self.communicator('teacher');s=self.communicator('student')
            await h.connect();hp=(await h.receive_json_from())['peer'];await h.send_json_to({'kind':'hello'});await h.receive_json_from();await h.receive_json_from()
            await s.connect();sp=(await s.receive_json_from())['peer'];await s.send_json_to({'kind':'hello'});await s.receive_json_from();await s.receive_json_from();await h.receive_json_from()
            await s.send_json_to({'kind':'signal','to':hp,'signal':{'description':{'type':'offer','sdp':'test'}}});self.assertEqual((await h.receive_json_from())['from'],sp)
            await s.send_json_to({'kind':'drawing','enabled':True});self.assertTrue(await s.receive_nothing(timeout=.1))
            stroke={'kind':'stroke','id':'test-stroke-001','boardVersion':0,'points':[[.1,.1],[.2,.2]],'color':'#2667ff','width':3}
            await s.send_json_to(stroke);self.assertTrue(await h.receive_nothing(timeout=.1))
            student_id=self.users['student'].pk
            for enabled in (True,False):
                await h.send_json_to({'kind':'drawing','student':student_id,'enabled':enabled})
                self.assertEqual((await h.receive_json_from())['exceptions'],[student_id] if enabled else [])
                self.assertEqual(await s.receive_json_from(),{'kind':'drawing','enabled':enabled})
            await s.send_json_to(stroke)
            self.assertTrue(await h.receive_nothing(timeout=.1))
            await h.send_json_to({'kind':'drawing','enabled':True});await h.receive_json_from();await s.receive_json_from()
            await s.send_json_to(stroke);self.assertEqual((await h.receive_json_from())['kind'],'stroke');await s.receive_json_from()
            await s.send_json_to({'kind':'clear'});self.assertTrue(await h.receive_nothing(timeout=.1))
            await h.send_json_to({'kind':'clear'});self.assertEqual((await h.receive_json_from())['kind'],'clear');await s.receive_json_from()
            await s.disconnect();await h.disconnect()
        async_to_sync(run)();self.assertEqual(Stroke.objects.count(),0)

class FaceEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users,cls.subject,cls.room=fixtures();cls.room.status='started';cls.room.save()
    def setUp(self):
        from django.core.cache import cache
        cache.clear();self.client.force_login(self.users['student'])
    def submit(self):return self.client.post(f'/meet/{self.room.pk}/verify-face/',data='{"frame":"test"}',content_type='application/json')
    def test_admission_required(self):self.assertEqual(self.submit().status_code,403)
    def test_motion_and_match_verify_without_finalizing_early(self):
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted')
        from django.core.cache import cache
        start = timezone.now()
        outcomes = [True, True, False, True, True, True, True, True, True, True]
        for i, matched in enumerate(outcomes):
            cache.clear()
            with patch('classroom.views.timezone.now',return_value=start+timedelta(seconds=i)), patch('classroom.vision.decode_frame',return_value=object()), patch('classroom.vision.verify_face',return_value={'matched':matched,'similarity':.8 if matched else .1,'motion':[i*.04,0,None]}):
                self.assertEqual(self.submit().json(),{'processed':True,'complete':i>=8})
            self.assertFalse(Attendance.objects.exists())
        self.assertEqual(IdentityCheck.objects.get().code,'verified')
        state=self.client.get(f'/meet/{self.room.pk}/state/').json();self.assertNotIn('identity',state)
        self.client.force_login(self.users['teacher']);self.assertEqual(self.client.get(f'/meet/{self.room.pk}/state/').json()['identity'][0]['message'],'Verified')
    def test_nonmatching_face_never_marks(self):
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted')
        with patch('classroom.vision.decode_frame',return_value=object()),patch('classroom.vision.verify_face',return_value={'matched':False,'similarity':.1}):self.submit()
        self.assertFalse(Attendance.objects.exists());self.assertEqual(IdentityCheck.objects.get().code,'not_matched')
    def test_camera_error_visible_only_to_teacher(self):
        from .vision import VisionError
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted')
        with patch('classroom.vision.decode_frame',side_effect=VisionError('no_face','No face detected')):self.submit()
        self.assertEqual(IdentityCheck.objects.get().code,'no_face');self.assertFalse(Attendance.objects.exists())
    def test_ended_class_does_not_mark(self):
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted');self.room.status='ended';self.room.save();self.assertEqual(self.submit().status_code,403)

class VisionTests(TestCase):
    def test_frame_rejects_bad_encoding(self):
        from .vision import decode_frame
        with self.assertRaises(ValueError):decode_frame('not valid base64!')
    def test_blank_has_no_face(self):
        import numpy as np
        from .vision import engine,VisionError
        with patch('classroom.face_demo._load') as model, self.assertRaises(VisionError) as caught:
            model.return_value.get.return_value=[]
            engine().feature(np.zeros((480,640,3),dtype=np.uint8))
        self.assertEqual(caught.exception.code,'unusable_face')

import os
from unittest import skipUnless
@skipUnless(os.getenv('GAZE_VISION_FIXTURES'),'Set GAZE_VISION_FIXTURES to the downloaded reference images')
class RealFaceTests(TestCase):
    def test_real_photo_matches_but_repeated_still_remains_pending(self):
        import base64,cv2,tempfile
        from pathlib import Path
        from django.core.files.base import ContentFile
        from django.core.cache import cache
        from .vision import decode_image,verify_face
        folder=Path(os.environ['GAZE_VISION_FIXTURES'])
        users,subject,room=fixtures();room.status='started';room.save();user=users['student']
        Admission.objects.create(session=room,student=user,state='admitted')
        with tempfile.TemporaryDirectory() as temp,override_settings(MEDIA_ROOT=temp):
            user.profile.photo.save('reference.png',ContentFile((folder/'astronaut.png').read_bytes()))
            reference=decode_image((folder/'astronaut.png').read_bytes())
            live=cv2.convertScaleAbs(reference,alpha=.92,beta=10)
            different=decode_image((folder/'grace_hopper.jpg').read_bytes())
            match=verify_face(live,room,user);wrong=verify_face(different,room,user)
            print('InsightFace scores:',match['similarity'],wrong['similarity'])
            self.assertTrue(match['matched']);self.assertFalse(wrong['matched'])
            self.client.force_login(user);cache.clear()
            encoded=base64.b64encode(cv2.imencode('.jpg',live)[1]).decode()
            import time
            for i in range(6):
                if i:time.sleep(1.05)
                response=self.client.post(f'/meet/{room.pk}/verify-face/',data=__import__('json').dumps({'frame':encoded}),content_type='application/json')
            self.assertEqual(response.status_code,200);self.assertFalse(Attendance.objects.exists())
            self.assertEqual(IdentityCheck.objects.get().code,'matching')

@override_settings(EMAIL_AUTOSEND=True)
class SMTPIntegrationTests(TransactionTestCase):
    def test_class_creation_sends_only_to_enrolled_semester_over_smtp(self):
        import socketserver,threading,time
        messages=[]
        class Sink(socketserver.StreamRequestHandler):
            def handle(self):
                self.wfile.write(b'220 local test SMTP\r\n');recipient=''
                while True:
                    line=self.rfile.readline()
                    if not line:return
                    command=line.decode().strip();verb=command.split(' ')[0].upper()
                    if verb in ['EHLO','HELO']:self.wfile.write(b'250-localhost\r\n250 AUTH PLAIN\r\n')
                    elif verb=='AUTH':self.wfile.write(b'235 authenticated\r\n')
                    elif verb=='RCPT':recipient=command;self.wfile.write(b'250 OK\r\n')
                    elif verb=='DATA':
                        self.wfile.write(b'354 send content\r\n');body=[]
                        while True:
                            part=self.rfile.readline()
                            if part in [b'.\r\n',b'']:break
                            body.append(part)
                        messages.append((recipient,b''.join(body)));self.wfile.write(b'250 accepted\r\n')
                    elif verb=='QUIT':self.wfile.write(b'221 bye\r\n');return
                    else:self.wfile.write(b'250 OK\r\n')
        server=socketserver.ThreadingTCPServer(('127.0.0.1',0),Sink);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            users,subject,room=fixtures();self.client.force_login(users['teacher'])
            with override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',EMAIL_HOST='127.0.0.1',EMAIL_PORT=server.server_address[1],EMAIL_USE_TLS=False,EMAIL_HOST_USER='test',EMAIL_HOST_PASSWORD='test',DEFAULT_FROM_EMAIL='teacher@example.com'):
                result=self.client.post(f'/subject/{subject.pk}/',{'title':'Email integration','scheduled_at':(timezone.now()+timedelta(days=2)).isoformat()})
                self.assertEqual(result.status_code,302)
                self.assertFalse(EmailDelivery.objects.exists())
                Session.objects.filter(title='Email integration').update(invitation_due=timezone.now())
                call_command('send_notifications',stdout=StringIO())
                for _ in range(100):
                    if EmailDelivery.objects.filter(status='sent').count()==1:break
                    time.sleep(.05)
                self.assertEqual(EmailDelivery.objects.filter(status='sent').count(),1)
            self.assertEqual(len(messages),1);self.assertTrue(any('student@example.com' in r for r,_ in messages));self.assertFalse(any('other_sem@example.com' in r for r,_ in messages));self.assertFalse(any('mba_student' in r for r,_ in messages))
            from email import message_from_bytes
            for recipient,raw in messages:
                msg=message_from_bytes(raw);body=msg.get_payload(0).get_payload(decode=True).decode()
                self.assertIn('Email integration',body)
                if 'other_sem' in recipient:self.assertNotIn('/meet/',body)
                else:self.assertIn('/meet/',body)
        finally:server.shutdown();server.server_close();thread.join()

class RelaySecurityTests(TransactionTestCase):
    setUp=SocketTests.setUp
    communicator=SocketTests.communicator
    def test_mode_and_relay_require_host_and_admission(self):
        import base64
        Admission.objects.create(session=self.room,student=self.users['student'],state='admitted')
        async def run():
            h=self.communicator('teacher');s=self.communicator('student')
            for c in [h,s]:
                await c.connect();await c.receive_json_from();await c.send_json_to({'kind':'hello'});await c.receive_json_from();await c.receive_json_from()
            await h.receive_json_from()
            await s.send_json_to({'kind':'mode','mode':'relay'});self.assertTrue(await h.receive_nothing(timeout=.1))
            await h.send_json_to({'kind':'mode','mode':'relay'});self.assertEqual((await h.receive_json_from())['mode'],'relay');await s.receive_json_from()
            frame={'kind':'relay_audio','data':base64.b64encode(bytes(3200)).decode()}
            await s.send_json_to(frame);self.assertEqual((await h.receive_json_from())['kind'],'relay_audio');self.assertTrue(await s.receive_nothing(timeout=.1))
            await s.send_json_to(dict(frame,seq=42))
            self.assertEqual((await h.receive_json_from())['kind'],'relay_audio')
            self.assertEqual(await s.receive_json_from(),{'kind':'relay_ack','seq':42})
            await Admission.objects.filter(session=self.room,student=self.users['student']).aupdate(state='denied')
            await h.send_json_to(frame)
            await s.send_json_to(frame)
            self.assertTrue(await h.receive_nothing(timeout=.2))
            self.assertTrue(await s.receive_nothing(timeout=.2))
            await s.disconnect();await h.disconnect()
        async_to_sync(run)()

class TimingAlphaTests(TestCase):
    def test_missing_interval_and_unusable_frame_restart_window(self):
        from .hold import match_window
        now = timezone.now()
        start = previous = now
        late = now + timedelta(seconds=6)
        self.assertEqual(match_window(start, previous, late, True), (late, False))
        self.assertEqual(match_window(start, late, late, False), (None, False))

class PrototypeAlphaTests(TestCase):
    def test_exact_threshold_and_different_embeddings(self):
        from .face_demo import compare
        import numpy as np
        reference = np.zeros(512, dtype=np.float32)
        reference[0] = 1
        self.assertEqual(compare(reference, reference, 1.0)['status'], 'MATCH')
        self.assertEqual(compare(reference, np.roll(reference, 1), .55)['status'], 'NO_MATCH')

class HistoryTests(TestCase):
    def setUp(self):
        self.users,self.subject,self.room=fixtures()
        self.room.status='ended'
        self.room.save()
    def test_personal_history_and_owner_register(self):
        student=self.users['student']
        self.client.force_login(student)
        self.assertContains(self.client.get('/'),'Absent')
        Attendance.objects.create(session=self.room,student=student,confidence=.8)
        self.assertContains(self.client.get('/'),'Present')
        url=f'/class-report/{self.room.pk}/'
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.users['other_teacher'])
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.users['teacher'])
        self.assertContains(self.client.get(url),'Present')
        self.assertNotContains(self.client.get('/reports/1/'),'Email delivery status')
    def test_removal_preserves_history(self):
        url=f'/subject/{self.subject.pk}/delete/'
        self.client.force_login(self.users['other_teacher'])
        self.assertEqual(self.client.post(url).status_code,404)
        self.client.force_login(self.users['teacher'])
        self.assertEqual(self.client.post(url).status_code,302)
        self.subject.refresh_from_db()
        self.assertTrue(self.subject.archived)
        self.assertTrue(Session.objects.filter(pk=self.room.pk).exists())

class LifecycleRepairTests(TestCase):
    def setUp(self):
        self.users,self.subject,self.room=fixtures()
        self.room.status='started'
        self.room.started_at=timezone.now()
        self.room.save()
        self.client.force_login(self.users['teacher'])

    def test_expired_imported_class_has_no_rejoin_or_lobby(self):
        self.room.started_at=timezone.now()-timedelta(days=10)
        self.room.save()
        response=self.client.get(f'/subject/{self.subject.pk}/')
        self.assertNotContains(response,'Rejoin classroom')
        self.room.refresh_from_db()
        self.assertEqual(self.room.status,'ended')
        self.assertIsNotNone(self.room.ended_at)
        self.assertEqual(self.client.get(f'/meet/{self.room.pk}/').status_code,302)

    def test_rejoin_then_end_from_subject(self):
        page=f'/subject/{self.subject.pk}/'
        self.assertContains(self.client.get(page),'Rejoin classroom')
        self.assertEqual(self.client.post(f'/meet/{self.room.pk}/end/',{'from_subject':'1'}).status_code,302)
        self.assertNotContains(self.client.get(page),'Rejoin classroom')
        self.client.force_login(self.users['student'])
        self.assertContains(self.client.get('/'),'Absent')
        self.assertEqual(self.client.get(f'/meet/{self.room.pk}/').status_code,302)
