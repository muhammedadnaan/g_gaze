from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import close_old_connections, transaction
from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Session, Profile, Notification, EmailDelivery

logger = logging.getLogger(__name__)
_mail_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='gaze-email')


def emit(room_id, payload):
    if payload.get('kind')=='status' and payload.get('status')=='ended':
        from .hub import close
        close(room_id)
    async_to_sync(get_channel_layer().group_send)(f'room_{room_id}', {'type': 'event', 'payload': payload})


def invalidate_invitations(room):
    room.invitation_due = None
    EmailDelivery.objects.filter(notification__session=room,
        status__in=['pending','failed']).update(status='superseded')


def schedule_changed(room, event):
    # Changes inside the original grace window are included in the first email.
    if room.invitation_due and timezone.now() < room.invitation_due:
        return
    invalidate_invitations(room)
    room.revision += 1
    room.save(update_fields=['revision','invitation_due'])
    queue_notifications(room, f'{event}:{room.revision}')


def cancel_scheduled(room):
    invalidate_invitations(room)
    room.status='cancelled'
    room.save(update_fields=['status','invitation_due'])
    queue_notifications(room,'cancelled')


def release_invitations():
    # Recheck the deadline under the same lock used to edit, start or cancel.
    due=Session.objects.filter(status='scheduled', invitation_due__lte=timezone.now())
    for pk in list(due.values_list('pk',flat=True)):
        with transaction.atomic():
            room=Session.objects.select_for_update().filter(pk=pk,status='scheduled',
                invitation_due__lte=timezone.now()).first()
            if room:
                queue_notifications(room,'scheduled',dispatch=False)
                room.invitation_due=None
                room.save(update_fields=['invitation_due'])


LABELS={'scheduled':'New class','started':'Class is live','cancelled':'Class cancelled',
        'moved':'Class rescheduled','updated':'Class updated'}


def queue_notifications(session, event, dispatch=True):
    subject = session.subject
    ids = []
    for profile in Profile.objects.filter(role='student', department=subject.department, admission_year=subject.admission_year).select_related('user'):
        direct = profile.semester == subject.semester
        if event != 'scheduled' and not direct:
            continue
        message = f'{subject.name}: {session.title} — {LABELS[event.split(":")[0]]}'
        note, _ = Notification.objects.get_or_create(user=profile.user, session=session, event=event, defaults={'direct': direct, 'message': message})
        if not direct:
            continue
        delivery, _ = EmailDelivery.objects.get_or_create(notification=note, defaults={'recipient': profile.user.email})
        ids.append(delivery.pk)
    if dispatch and ids and settings.EMAIL_AUTOSEND:
        transaction.on_commit(lambda: dispatch_async(ids))


def dispatch_async(ids):
    def job():
        close_old_connections()
        try:
            deliver_pending(ids)
        except Exception:
            logger.exception('Email dispatcher failed; queued records remain available for retry')
        finally:
            close_old_connections()
    return _mail_executor.submit(job)


def deliver_pending(ids=None):
    if ids is None:
        release_invitations()
    query = EmailDelivery.objects.filter(notification__direct=True, notification__user__profile__role='student', notification__user__profile__department=F('notification__session__subject__department'), notification__user__profile__semester=F('notification__session__subject__semester'), notification__user__profile__admission_year=F('notification__session__subject__admission_year'), status__in=['pending', 'failed'], attempts__lt=3)
    if ids is not None:
        query = query.filter(pk__in=ids)
    else:
        from django.db.models import Q
        query = query.filter(Q(status='pending') | Q(updated_at__lt=timezone.now()-timedelta(seconds=60)))
    results = []
    for pk in list(query.values_list('pk', flat=True)):
        if not EmailDelivery.objects.filter(pk=pk, status__in=['pending', 'failed']).update(status='sending', attempts=F('attempts')+1, updated_at=timezone.now()):
            continue
        item = EmailDelivery.objects.select_related('notification__session__subject__teacher', 'notification__user').get(pk=pk)
        note, session = item.notification, item.notification.session
        kind=note.event.split(':')[0]
        expected={'started':'started','cancelled':'cancelled'}.get(kind,'scheduled')
        version = note.event.partition(':')[2] or '0'
        if session.status != expected or (expected=='scheduled' and version != str(session.revision)):
            item.status='superseded'
            item.save(update_fields=['status','updated_at'])
            continue
        label=LABELS[kind]
        subject = session.subject
        when = timezone.localtime(session.scheduled_at).strftime('%d %b %Y, %I:%M %p %Z')
        context = {'label':label,'note': note, 'session': session, 'subject': subject, 'when': when, 'url': f'{settings.PUBLIC_BASE_URL}/meet/{session.pk}/', 'teacher': subject.teacher.first_name or subject.teacher.username}
        plain = '\n'.join([f'Hello {note.user.first_name or note.user.username},', '', f'{subject.name}: {session.title} — {label}', f'Teacher: {context["teacher"]}', f'Department: {subject.department}', f'Semester: {subject.semester}', f'Time: {when}', '', 'This class has been cancelled.' if kind=='cancelled' else f'Join classroom: {context["url"]}\nTeacher approval is required.' if note.direct else 'Department broadcast: this class belongs to another semester. It is for information only; your classroom access has not changed.'])
        try:
            if settings.EMAIL_BACKEND.endswith('smtp.EmailBackend') and not (settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD):
                raise ValueError('SMTP login/key missing in .env')

            email = EmailMultiAlternatives(f'G-Gaze | {label}: {session.title}', plain, settings.DEFAULT_FROM_EMAIL, [item.recipient])
            email.attach_alternative(render_to_string('emails/class_notification.html', context), 'text/html')
            if email.send(fail_silently=False) != 1:
                raise RuntimeError('Mail backend did not accept the message')
            item.status = 'simulated' if settings.EMAIL_BACKEND.endswith('console.EmailBackend') else 'sent'
            item.error = ''
        except Exception as exc:
            item.status = 'failed'
            item.error = str(exc)[:500]
            logger.warning('Email delivery %s failed (%s)', pk, type(exc).__name__)
        item.save(update_fields=['status', 'error', 'updated_at'])
        results.append((pk, item.status))
    return results
