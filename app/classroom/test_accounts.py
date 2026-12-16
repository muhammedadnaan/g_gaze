import re
import tempfile
from io import BytesIO
from datetime import timedelta
from unittest.mock import patch
from PIL import Image
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from django.test import Client,TestCase,override_settings
from django.utils import timezone
from .models import Profile,EmailCode
from .forms import RegistrationForm
from .tests import fixtures

@override_settings(DEBUG=True,EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',TEACHER_KEYS={'MCA':'demo-choice'})
class Accounts(TestCase):
    def setUp(self):
        cache.clear()
        self.email='student@example.org'
        self.password='Course!Alpha88gg'
        self.data=dict(name='Example',username='demo',department='MCA',semester=1,
            password1=self.password,password2=self.password)
        self.url='/register/student/'

    def verify(self):
        self.assertEqual(self.client.post(self.url,{'email':self.email}).status_code,302)
        code=re.search(r'\b\d{6}\b',mail.outbox[-1].body)[0]
        self.assertEqual(self.client.post(self.url,{'code':code}).status_code,302)

    @patch('classroom.vision.validate_reference')
    def test_student(self,validate):
        page=self.client.get(self.url)
        self.assertNotContains(page,'Send code')
        self.assertNotContains(page,'name="admission_number"')
        self.assertNotContains(page,'name="admission_year"')
        image=BytesIO()
        Image.new('RGB',(16,16)).save(image,'PNG')
        with tempfile.TemporaryDirectory() as tmp,override_settings(MEDIA_ROOT=tmp):
            response=self.client.post(self.url,{**self.data,'email':self.email,
                'photo':SimpleUploadedFile('a.png',image.getvalue(),content_type='image/png')})
            self.assertRedirects(response,'/',fetch_redirect_response=False)
        self.assertEqual(User.objects.get().email,self.email)
        self.assertIsNone(Profile.objects.get().admission_number)
        self.assertEqual(Profile.objects.get().admission_year,timezone.localdate().year)
        self.assertFalse(EmailCode.objects.exists())
        self.assertFalse(getattr(mail,"outbox",[]))
        self.assertEqual(self.client.session['_auth_user_id'],str(User.objects.get().pk))

    def test_teacher(self):
        self.url='/register/teacher/'
        self.assertNotContains(self.client.get(self.url),'Send code')
        self.client.post(self.url,dict(self.data,email=self.email,teacher_key='bad'))
        self.assertFalse(User.objects.exists())
        response=self.client.post(self.url,dict(self.data,email=self.email,teacher_key='demo-choice'))
        self.assertRedirects(response,'/',fetch_redirect_response=False)
        self.assertIsNone(Profile.objects.get().admission_number)
        self.assertFalse(getattr(mail,"outbox",[]))

    def test_expiry_and_resend(self):
        users,_,_=fixtures()
        self.url="/recover/"
        self.email=users["student"].email
        self.client.post(self.url,dict(email=self.email))
        self.client.post(self.url,dict(action='resend'))
        self.assertEqual(len(mail.outbox),1)
        EmailCode.objects.update(created=timezone.now()-timedelta(minutes=6))
        self.client.post(self.url,dict(code=re.search(r'\d{6}',mail.outbox[0].body)[0]))
        self.assertIsNone(EmailCode.objects.get().verified)
        self.client.post(self.url,dict(action='resend'))
        self.assertEqual(len(mail.outbox),2)
        code=re.search(r'\d{6}',mail.outbox[-1].body)[0]
        for i in range(5):
            self.client.post(self.url,dict(code='111111' if code!='111111' else '222222'))
        self.client.post(self.url,dict(code=code))
        self.assertIsNone(EmailCode.objects.get().verified)

    @override_settings(RESTRICT_STUDENT_EMAIL=True,ALLOWED_STUDENT_DOMAINS={'college.edu'})
    def test_domain(self):
        self.assertIn('email',RegistrationForm({'email':'student@wrongcollege.edu'},role='student').errors)
        self.assertNotIn('email',RegistrationForm({'email':'student@COLLEGE.edu'},role='student').errors)

    def test_recover(self):
        users,subject,room=fixtures()
        self.url='/recover/'
        for name in ['student','teacher']:
            user=users[name]
            old=Client()
            old.force_login(user)
            self.email=user.email
            self.verify()
            self.client.post(self.url,dict(new_password1=self.password,new_password2=self.password))
            self.assertEqual(old.get('/').status_code,302)
            self.assertTrue(Client().login(username=name,password=self.password))
            self.assertFalse(EmailCode.objects.exists())

    def test_number_in_reports(self):
        users,subject,room=fixtures()
        Profile.objects.filter(user=users['student']).update(admission_number='007MCA')
        room.status='ended'
        room.save()
        self.client.force_login(users['teacher'])
        for path in ['/reports/1/',f'/class-report/{room.pk}/']:
            self.assertContains(self.client.get(path),'007MCA')
        self.client.force_login(users['student'])
        self.assertEqual(self.client.get('/reports/1/').status_code,403)
