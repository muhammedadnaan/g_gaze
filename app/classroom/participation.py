from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .models import Admission, Attendance, Connection, IdentityCheck, Session

TIMEOUT = timedelta(seconds=15)


def touch(room_id, user_id, peer, closing=False):
    now = timezone.now()
    with transaction.atomic():
        admission = Admission.objects.select_for_update().filter(
            session_id=room_id, student_id=user_id, state='admitted',
            session__status='started', session__ended_at=None).first()
        if not admission:
            return
        if closing:
            row = Connection.objects.filter(peer=peer, admission=admission, closed=False).first()
            if row:
                # A delayed disconnect is not evidence of continued participation.
                row.seen = now if now-row.seen <= TIMEOUT else row.seen
                row.closed = True
                row.save(update_fields=['seen','closed'])
            return
        row, _ = Connection.objects.get_or_create(
            peer=peer, defaults=dict(admission=admission, opened=now, seen=now))
        if row.closed or now-row.seen > TIMEOUT:
            # Preserve the last confirmed interval. No credit for a silent gap.
            Connection.objects.filter(pk=row.pk).update(peer=None, closed=True)
            row = Connection(admission=admission, peer=peer, opened=now)
        row.seen = now
        row.closed = closing
        row.save()


def pause(room_id, user_id, peer):
    with transaction.atomic():
        admission = Admission.objects.select_for_update().filter(
            session_id=room_id, student_id=user_id, state='admitted').first()
        if admission:
            Connection.objects.filter(peer=peer, admission=admission,
                closed=False).update(closed=True)


def duration(room, admission, now):
    start = room.started_at or room.scheduled_at
    end = room.ended_at or now
    cursor = start
    elapsed = timedelta()
    for row in sorted(admission.connections.all(), key=lambda r:r.opened):
        last = row.seen
        if not row.closed and timedelta(0) <= end-last <= TIMEOUT:
            last = end
        stop = min(last, end)
        elapsed += max(timedelta(), stop-max(cursor, row.opened))
        cursor = max(cursor, stop)
    return elapsed.total_seconds(), max(0, (end-start).total_seconds())


def verification_issue(room, check):
    if not check or check.code != 'verified':
        return (check.message if check else None) or 'No verification'
    if not check.sample_at or not room.ended_at:
        return 'Verification time unavailable'
    if check.sample_at > room.ended_at:
        return 'Verified after class ended'
    if room.started_at and check.sample_at < room.started_at:
        return 'Verified before class started'
    return None


def meets_minimum(seconds,total,minimum):
    return total > 0 and round(seconds*1_000_000)*100 >= round(total*1_000_000)*minimum


def time_label(seconds,total,minimum):
    if not total:
        return 'Unavailable'
    percent=f'{100*seconds/total:.2f}'
    if not meets_minimum(seconds,total,minimum) and float(percent)>=minimum:
        percent=f'<{minimum}'
    minutes,centiseconds=divmod(round(seconds*100),6000)
    return f'{minutes}m {centiseconds/100:05.2f}s ({percent}%)'


def finalize(room):
    IdentityCheck.objects.filter(session=room).update(motion={})
    verified = {c.student_id:c for c in IdentityCheck.objects.filter(session=room, code='verified',student__eligible_sessions=room)}
    for a in Admission.objects.filter(session=room, state='admitted').prefetch_related('connections'):
        check = verified.get(a.student_id)
        seconds,total = duration(room, a, room.ended_at)
        if not verification_issue(room,check) and meets_minimum(seconds,total,room.minimum_percent):
            Attendance.objects.get_or_create(session=room, student_id=a.student_id,
                defaults={'method':'face-duration','confidence':check.similarity or 0})


@transaction.atomic
def expire(pk, cutoff):
    room = Session.objects.select_for_update().get(pk=pk)
    contact = room.host_seen_at or room.started_at or room.scheduled_at
    if room.status == 'started' and contact <= cutoff:
        room.status = 'ended'
        room.ended_at = room.ended_at or contact
        room.drawing_enabled = False
        room.drawing_exceptions = []
        room.save()
        finalize(room)
        from .services import emit
        transaction.on_commit(lambda:emit(room.pk,{'kind':'status','status':'ended'}))
