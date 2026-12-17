from .participation import touch, pause
"""Room-scoped signaling, board events, and optional server-relayed A/V."""
import base64
import math
import re
import time
import uuid

from asgiref.sync import async_to_sync
from channels.generic.websocket import JsonWebsocketConsumer
from django.conf import settings
from django.db import transaction

from .models import Session, Admission, Stroke
from .views import eligible


class MeetingConsumer(JsonWebsocketConsumer):
    def connect(self):
        self.user = self.scope['user']
        self.room_id = self.scope['url_route']['kwargs']['room_id']
        self.active = False
        self.rates = {}
        self.media = {'audio': False, 'video': False}
        try:
            self.session = Session.objects.select_related('subject').get(pk=self.room_id)
        except Session.DoesNotExist:
            self.close(code=4404)
            return
        if self.session.status in ('ended','cancelled') or self.session.ended_at:
            self.close(code=4404)
            return
        if not eligible(self.user, self.session):
            self.close(code=4403)
            return
        self.host = self.session.subject.teacher_id == self.user.pk
        # Store a query, never its result. Check admission and class state together
        # for each incoming and outgoing relay packet without loading full models.
        rooms = Session.objects.filter(pk=self.room_id, status='started',
                                       ended_at=None, media_mode='relay')
        if self.host:
            rooms = rooms.filter(subject__teacher_id=self.user.pk)
        else:
            rooms = rooms.filter(admission__student_id=self.user.pk, admission__state='admitted')
        self.relay_rooms = rooms.values_list('host_seen_at', 'started_at', 'scheduled_at')
        self.peer = uuid.uuid4().hex
        self.group = f'room_{self.room_id}'
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()
        self.send_json({'kind': 'connected', 'peer': self.peer})

    def permitted(self):
        self.session.refresh_from_db()
        if self.session.status != 'started' or self.session.ended_at:
            return False
        from datetime import timedelta
        from django.utils import timezone
        last = self.session.host_seen_at or self.session.started_at or self.session.scheduled_at
        if last <= timezone.now()-timedelta(minutes=30):
            return False
        return (self.host or Admission.objects.filter(session=self.session, student=self.user, state='admitted').exists())

    def relay_permitted(self):
        from datetime import timedelta
        from django.utils import timezone
        if not self.active or not settings.RELAY_ENABLED:
            return False
        row = self.relay_rooms.all().first()
        return bool(row and (row[0] or row[1] or row[2]) > timezone.now()-timedelta(minutes=30))

    def drawing_state(self):
        if self.host:
            return {'enabled': self.session.drawing_enabled,
                    'exceptions': self.session.drawing_exceptions}
        return {'enabled': self.session.can_draw(self.user.pk)}

    def broadcast(self, payload):
        async_to_sync(self.channel_layer.group_send)(self.group, {'type': 'event', 'payload': payload})

    def limited(self, key, interval):
        now = time.monotonic()
        if now - self.rates.get(key, 0) < interval:
            return True
        self.rates[key] = now
        return False

    def receive(self, text_data=None, bytes_data=None, **kwargs):
        if not text_data or len(text_data) > 250_000:
            self.close(code=4400)
            return
        try:
            super().receive(text_data=text_data, **kwargs)
        except (ValueError, TypeError, KeyError):
            self.send_json({'kind': 'error', 'message': 'Invalid meeting message.'})

    def identity(self):
        return {'peer': self.peer, 'user': self.user.pk, 'name': self.user.first_name or self.user.username, 'host': self.host, 'media': self.media}

    def receive_json(self, data, **kwargs):
        if not isinstance(data, dict):
            return
        kind = data.get('kind')
        if settings.LIVEKIT_URL and kind in ('mode','signal','relay_request'):
            return
        if kind in ('relay_video','relay_audio'):
            if not self.relay_permitted():
                return
            seq = data.get('seq')
            if type(seq) is not int or not 0 < seq < 2**53:
                seq = None
            is_video = kind == 'relay_video'
            if self.limited(kind, .12 if is_video else .06):
                if seq is not None:
                    self.send_json({'kind':'relay_ack','seq':seq})
                return
            encoded = data.get('data')
            if not isinstance(encoded, str) or len(encoded) > (130_000 if is_video else 9000):
                return
            raw = base64.b64decode(encoded, validate=True)
            if is_video and not raw.startswith(b'\xff\xd8'):
                return
            if not is_video and (len(raw) % 2 or not 1600 <= len(raw) <= 6400):
                return
            packet = {'kind': kind, 'peer': self.peer, 'data': encoded}
            if seq is not None:
                packet['seq'] = seq
            self.broadcast(packet)
            return
        if not self.permitted():
            self.send_json({'kind': 'blocked', 'message': 'Teacher admission and a live class are required.'})
            return
        if kind == 'hello':
            if self.active:
                return
            hub_config = None
            if settings.LIVEKIT_URL and self.session.media_mode!='relay':
                from . import hub
                try:
                    hub_config = hub.provision(self.room_id,self.peer,self.identity()['name'])
                except (OSError,ValueError):
                    self.send_json({'kind':'error','message':'Media hub unavailable. Retrying…'})
                    return
                if not self.permitted():
                    if self.session.ended_at or self.session.status!='started':
                        hub.close(self.room_id)
                    self.send_json({'kind':'blocked','message':'Class no longer available.'})
                    return
            if not self.host and not hub_config:
                touch(self.room_id, self.user.pk, self.peer)
            self.active = True
            self.send_json({'kind': 'ready', **self.identity(), 'drawing': self.drawing_state()['enabled'], **self.drawing_state(), 'mode': 'hub' if hub_config else self.session.media_mode, 'hub':hub_config, 'boardVersion': self.session.board_version, 'strokes': list(Stroke.objects.filter(session=self.session).order_by('-id')[:6000].values('points', 'color', 'width', 'client_id'))[::-1]})
            self.broadcast({'kind': 'peer', **self.identity()})
            return
        if not self.active:
            return
        if kind=='hub_failure' and settings.LIVEKIT_URL and settings.RELAY_ENABLED:
            if not self.host:
                if not self.limited(kind,15):
                    self.broadcast({'kind':'relay_request',**self.identity()})
                return
            Session.objects.filter(pk=self.room_id,status='started').update(media_mode='relay')
            self.broadcast({'kind':'mode','mode':'relay'})
            return
        if kind == 'presence_pause' and not self.host:
            pause(self.room_id, self.user.pk, self.peer)
            self.rates.pop('presence', None)
            return
        if kind == 'presence' and not self.host:
            if not self.limited('presence', 2):
                touch(self.room_id, self.user.pk, self.peer)
            return
        if kind in ['signal', 'present']:
            target = data.get('to')
            if not isinstance(target, str) or not re.fullmatch(r'[0-9a-f]{32}', target):
                return
            payload = {'kind': kind, 'from': self.peer, 'to': target, **self.identity()}
            if kind == 'signal':
                if self.session.media_mode != 'webrtc':
                    return
                signal = data.get('signal')
                if not isinstance(signal, dict) or len(str(signal)) > 100_000:
                    return
                payload['signal'] = signal
            self.broadcast(payload)
        elif kind == 'media_state':
            self.media = {'audio': data.get('audio') is True, 'video': data.get('video') is True}
            if not self.host and not self.media['video']:
                from .models import IdentityCheck
                from django.utils import timezone
                IdentityCheck.objects.filter(session=self.session,student=self.user).exclude(code='verified').update(
                    code='paused',message='Camera off',sample_at=timezone.now(),match_start=None,motion={})
            self.broadcast({'kind': 'media_state', **self.identity()})
        elif kind == 'relay_request':
            if not self.limited('relay_request', 15):
                self.broadcast({'kind': 'relay_request', **self.identity()})
        elif kind == 'mode' and self.host:
            mode = data.get('mode')
            if mode not in ['relay', 'webrtc'] or (mode == 'relay' and not settings.RELAY_ENABLED):
                return
            self.session.media_mode = mode
            self.session.save(update_fields=['media_mode'])
            self.broadcast({'kind': 'mode', 'mode': mode})
        elif kind == 'drawing' and self.host:
            enabled = data.get('enabled')
            if type(enabled) is not bool:
                return
            with transaction.atomic():
                room = Session.objects.select_for_update().get(pk=self.room_id)
                if room.status != 'started' or room.ended_at:
                    return
                if 'student' in data:
                    student = data['student']
                    if type(student) is not int or not Admission.objects.filter(
                            session=room, student_id=student, state='admitted').exists():
                        return
                    exceptions = set(room.drawing_exceptions)
                    if enabled == room.drawing_enabled:
                        exceptions.discard(student)
                    else:
                        exceptions.add(student)
                    room.drawing_exceptions = sorted(exceptions)
                else:
                    room.drawing_enabled = enabled
                    room.drawing_exceptions = []
                room.save(update_fields=['drawing_enabled', 'drawing_exceptions'])
            self.broadcast({'kind': 'drawing'})
        elif kind == 'clear' and self.host:
            with transaction.atomic():
                session = Session.objects.select_for_update().get(pk=self.room_id)
                Stroke.objects.filter(session=session).delete()
                session.board_version += 1
                session.save(update_fields=['board_version'])
            self.broadcast({'kind': 'clear', 'boardVersion': session.board_version})
        elif kind == 'stroke':
            self.stroke(data)

    def stroke(self, data):
        if not self.host and not self.session.can_draw(self.user.pk):
            return
        points, color, width = data.get('points'), data.get('color'), data.get('width')
        client_id = data.get('id', '')
        if not isinstance(client_id, str) or not re.fullmatch(r'[a-zA-Z0-9-]{8,36}', client_id):
            return
        if not isinstance(points, list) or not 2 <= len(points) <= 120:
            return
        if not all(isinstance(p, list) and len(p) == 2 and all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in p) for p in points):
            return
        if not isinstance(color, str) or (color != 'erase' and not re.fullmatch(r'#[0-9a-fA-F]{6}', color)) or type(width) is not int or not 1 <= width <= (36 if color == 'erase' else 12):
            return
        with transaction.atomic():
            session = Session.objects.select_for_update().get(pk=self.room_id)
            if session.status != 'started' or (not self.host and not session.can_draw(self.user.pk)) or data.get('boardVersion') != session.board_version:
                return
            if Stroke.objects.filter(session=session).count() >= 6000:
                self.send_json({'kind': 'error', 'message': 'Board full. Ask the teacher to clear it.'})
                return
            stroke, created = Stroke.objects.get_or_create(session=session, client_id=client_id, defaults={'author': self.user, 'points': points, 'color': color, 'width': width})
        if created:
            self.broadcast({'kind': 'stroke', 'peer': self.peer, 'id': client_id, 'points': points, 'color': color, 'width': width, 'boardVersion': session.board_version})

    def event(self, event):
        payload = event['payload']
        kind = payload['kind']
        if kind == 'status':
            self.send_json(payload)
            if payload['status'] == 'ended':
                self.active = False
            return
        if kind in ['requests', 'relay_request']:
            if self.host:
                self.send_json(payload)
            return
        if kind == 'admission':
            if self.host or payload['user'] == self.user.pk:
                self.send_json(payload)
            return
        if kind in ('relay_audio','relay_video'):
            # Acknowledge after dispatch through the channel layer. No media
            # echo, and legacy clients receive no unsolicited acknowledgements.
            if payload['peer'] == self.peer:
                if 'seq' in payload:
                    self.send_json({'kind':'relay_ack','seq':payload['seq']})
            elif self.relay_permitted():
                self.send_json(payload)
            return
        if not self.active or not self.permitted():
            return
        if kind == 'drawing':
            self.send_json({'kind': kind, **self.drawing_state()})
            return
        if payload.get('to') and payload['to'] != self.peer:
            return
        self.send_json(payload)

    def disconnect(self, code):
        if hasattr(self, 'group'):
            if self.active:
                if not self.host:
                    touch(self.room_id, self.user.pk, self.peer, closing=True)
                self.broadcast({'kind': 'left', 'peer': self.peer})
            async_to_sync(self.channel_layer.group_discard)(self.group, self.channel_name)
