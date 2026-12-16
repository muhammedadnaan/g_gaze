from django.core.validators import MinValueValidator, MaxValueValidator
import uuid
from django.utils import timezone
from django.db import transaction


def batch_year(semester=1):
    return timezone.localdate().year - ((semester or 1)-1)//2

from django.db import models
from django.conf import settings
from django.db.models import Q
DEPARTMENTS=[('MCA','MCA'),('MBA','MBA')]
SEMESTERS=[(i,f'Semester {i}') for i in range(1,5)]
class Profile(models.Model):
    admission_number = models.CharField(max_length=40, unique=True, null=True, blank=True)

    admission_year = models.PositiveSmallIntegerField(null=True, blank=True)

    def save(self, *args, **kwargs):
        self.admission_number = (self.admission_number or '').strip().upper() or None
        if self.role == 'student' and self.admission_year is None:
            self.admission_year = batch_year(self.semester)
        super().save(*args, **kwargs)

    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='profile')
    role=models.CharField(max_length=7,choices=[('teacher','Teacher'),('student','Student')])
    department=models.CharField(max_length=3,choices=DEPARTMENTS)
    semester=models.PositiveSmallIntegerField(null=True,blank=True,choices=SEMESTERS)
    photo=models.ImageField(upload_to='references/',blank=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=Q(role='teacher',semester__isnull=True)|Q(role='student',semester__gte=1,semester__lte=4),name='valid_role_semester')]
class Subject(models.Model):
    admission_year = models.PositiveSmallIntegerField(default=batch_year)


    archived=models.BooleanField(default=False)
    name=models.CharField(max_length=100)
    teacher=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    department=models.CharField(max_length=3,choices=DEPARTMENTS)
    semester=models.PositiveSmallIntegerField(choices=SEMESTERS)
    def __str__(self):return self.name
    class Meta:
        constraints=[models.UniqueConstraint(fields=['teacher','semester','admission_year','name'],name='unique_batch_subject')]
class Session(models.Model):
    invitation_due = models.DateTimeField(null=True, blank=True, db_index=True)
    revision = models.PositiveIntegerField(default=0)

    roster = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='eligible_sessions', blank=True)
    roster_saved = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(ended_at__isnull=True) | Q(status='ended'),
                                               name='end_time_requires_ended')]

    def save(self, *args, **kwargs):
        if self.ended_at and self.status != 'ended':
            self.status = 'ended'
            self.drawing_enabled = False
            self.drawing_exceptions = []
            if kwargs.get('update_fields'):
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'status','drawing_enabled','drawing_exceptions'}
        if self.status in ('scheduled','cancelled') or self.roster_saved:
            return super().save(*args, **kwargs)
        with transaction.atomic():
            self.roster_saved = True
            if kwargs.get('update_fields'):
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'roster_saved'}
            super().save(*args, **kwargs)
            members = Profile.objects.filter(role='student', department=self.subject.department,
                semester=self.subject.semester, admission_year=self.subject.admission_year,
                user__date_joined__lte=self.started_at or timezone.now())
            self.roster.set(members.values_list('user_id', flat=True))


    minimum_percent = models.PositiveSmallIntegerField(default=60, validators=[MinValueValidator(1), MaxValueValidator(100)])
    host_seen_at=models.DateTimeField(null=True,blank=True)
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    subject=models.ForeignKey(Subject,on_delete=models.CASCADE,related_name='classes')
    title=models.CharField(max_length=150)
    scheduled_at=models.DateTimeField()
    status=models.CharField(max_length=10,default='scheduled',choices=[('scheduled','Scheduled'),('cancelled','Cancelled'),('started','Live'),('ended','Ended')])
    started_at=models.DateTimeField(null=True,blank=True)
    ended_at=models.DateTimeField(null=True,blank=True)
    drawing_enabled=models.BooleanField(default=False)
    drawing_exceptions = models.JSONField(default=list, blank=True)

    def can_draw(self, user_id):
        return self.drawing_enabled != (user_id in self.drawing_exceptions)

    media_mode=models.CharField(max_length=10,default='webrtc',choices=[('webrtc','Standard'),('relay','Compatibility')])
    board_version=models.PositiveIntegerField(default=0)
class Admission(models.Model):
    session=models.ForeignKey(Session,on_delete=models.CASCADE)
    student=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    state=models.CharField(max_length=10,default='pending',choices=[('pending','Pending'),('admitted','Admitted'),('denied','Denied')])
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['session','student'],name='unique_admission')]
class Attendance(models.Model):
    reason = models.CharField(max_length=500, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="attendance_approvals")
    session=models.ForeignKey(Session,on_delete=models.CASCADE)
    student=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    verified_at=models.DateTimeField(auto_now_add=True)
    confidence=models.FloatField()
    method=models.CharField(max_length=20,default='lbph')
    class Meta:
        constraints=[models.UniqueConstraint(fields=['session','student'],name='unique_attendance')]
class Notification(models.Model):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    session=models.ForeignKey(Session,on_delete=models.CASCADE)
    event=models.CharField(max_length=20)
    message=models.CharField(max_length=250)
    direct=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['user','session','event'],name='unique_notification')]
class EmailDelivery(models.Model):
    notification=models.OneToOneField(Notification,on_delete=models.CASCADE)
    recipient=models.EmailField()
    status=models.CharField(max_length=10,default='pending')
    attempts=models.PositiveIntegerField(default=0)
    error=models.TextField(blank=True)
    updated_at=models.DateTimeField(auto_now=True)
class Stroke(models.Model):
    client_id=models.CharField(max_length=36,null=True,blank=True)
    session=models.ForeignKey(Session,on_delete=models.CASCADE)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    points=models.JSONField()
    color=models.CharField(max_length=7)
    width=models.PositiveSmallIntegerField(default=3)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['session','client_id'],name='unique_stroke_segment')]

class IdentityCheck(models.Model):
    motion = models.JSONField(default=dict, blank=True)
    session=models.ForeignKey(Session,on_delete=models.CASCADE)
    student=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    code=models.CharField(max_length=40)
    message=models.CharField(max_length=250)
    similarity=models.FloatField(null=True)
    match_start=models.DateTimeField(null=True)
    sample_at=models.DateTimeField(null=True)
    checked_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['session','student'],name='unique_identity_check')]

class Connection(models.Model):
    admission = models.ForeignKey(Admission, on_delete=models.CASCADE, related_name='connections')
    peer = models.CharField(max_length=32, unique=True, null=True)
    opened = models.DateTimeField()
    seen = models.DateTimeField()
    closed = models.BooleanField(default=False)

class EmailCode(models.Model):
    key = models.UUIDField(primary_key=True, default=uuid.uuid4)
    email = models.EmailField()
    purpose = models.CharField(max_length=10)
    digest = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    verified = models.DateTimeField(null=True)
    reset_token = models.CharField(max_length=100, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['email','purpose'], name='one_email_challenge')]
