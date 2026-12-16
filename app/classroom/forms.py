import secrets
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.conf import settings
from django.utils import timezone
from .models import Profile, Subject, Session, DEPARTMENTS, SEMESTERS
def check_student_domain(email):
    if settings.RESTRICT_STUDENT_EMAIL and email.rsplit('@',1)[-1].lower() not in settings.ALLOWED_STUDENT_DOMAINS:
        raise forms.ValidationError('Please use an approved institutional email address.')


class RegistrationForm(UserCreationForm):
    name=forms.CharField(max_length=100)
    email=forms.EmailField()
    department=forms.ChoiceField(choices=DEPARTMENTS)
    teacher_key=forms.CharField(required=False,widget=forms.PasswordInput)
    semester=forms.TypedChoiceField(choices=SEMESTERS,coerce=int,required=False)
    photo=forms.ImageField(required=False)
    class Meta:
        model=User
        fields=['name','email','username','department','teacher_key','semester','photo','password1','password2']
    def __init__(self,*args,role,**kwargs):
        super().__init__(*args,**kwargs);self.role=role
        if role=='teacher':
            self.fields.pop('semester');self.fields.pop('photo');self.fields['teacher_key'].required=True
        else:
            self.fields.pop('teacher_key');self.fields['semester'].required=True;self.fields['photo'].required=True
    def clean_email(self):
        email=self.cleaned_data['email'].lower()
        if self.role=='student':
            check_student_domain(email)
        if User.objects.filter(email__iexact=email).exists():raise forms.ValidationError('This email already has an account.')
        return email
    def clean_photo(self):
        photo=self.cleaned_data.get('photo')
        if photo:
            if photo.size>4*1024*1024:raise forms.ValidationError('Choose an image smaller than 4 MB.')
            from .vision import validate_reference, VisionError
            raw=photo.read();photo.seek(0)
            try:validate_reference(raw)
            except VisionError as exc:raise forms.ValidationError(exc.message)
        return photo
    def clean(self):
        data=super().clean()
        if self.role=='teacher':
            expected=settings.TEACHER_KEYS.get(data.get('department'),'')
            if not expected or not secrets.compare_digest(data.get('teacher_key','').encode(),expected.encode()):self.add_error('teacher_key','Incorrect department key.')
        return data
    def save(self,commit=True):
        user=super().save(commit=False);user.email=self.cleaned_data['email'];user.first_name=self.cleaned_data['name']
        user.save()
        Profile.objects.create(user=user,role=self.role,department=self.cleaned_data['department'],semester=self.cleaned_data.get('semester') if self.role=='student' else None,photo=self.cleaned_data.get('photo') or '')
        return user
class SubjectForm(forms.ModelForm):
    class Meta:model=Subject;fields=['name']
class ScheduleForm(forms.ModelForm):
    scheduled_at=forms.DateTimeField(widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M',attrs={'type':'datetime-local'}),help_text='Time zone: '+settings.TIME_ZONE)
    class Meta:model=Session;fields=['title','scheduled_at']
    def save(self,commit=True):
        if self.instance._state.adding:
            self.instance.minimum_percent=60
        return super().save(commit=commit)
    def clean_scheduled_at(self):
        value=self.cleaned_data['scheduled_at']
        if value<timezone.now():raise forms.ValidationError('Choose a future time.')
        return value
