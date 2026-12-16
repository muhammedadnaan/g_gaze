"""Server-only LiveKit provisioning. The browser never receives the API secret."""
import json
import logging
import time
import urllib.error
import urllib.request

from django.conf import settings

log = logging.getLogger(__name__)


def room_name(pk):
    return f'ggaze-{pk}'


def sign(grants, **claims):
    import jwt
    now = int(time.time())
    return jwt.encode(dict(iss=settings.LIVEKIT_API_KEY, nbf=now-5, exp=now+60,
                           video=grants, **claims), settings.LIVEKIT_API_SECRET, algorithm='HS256')


def rpc(method, body):
    token = sign({'roomList': True} if method == 'ListRooms' else {'roomCreate': True})
    url = settings.LIVEKIT_API_URL.rstrip('/') + '/twirp/livekit.RoomService/' + method
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if method == 'DeleteRoom' and exc.code == 404:
            return {}
        raise


def provision(pk, peer, name):
    room = room_name(pk)
    # Idempotent. The server disables participant-created rooms so an old
    # join token cannot recreate a class after Django deletes it.
    rpc('CreateRoom', {'name':room,'emptyTimeout':300,'departureTimeout':60})
    token = sign({'roomJoin':True, 'room':room, 'canPublish':True,
                  'canPublishSources':['camera','microphone'],
                  'canSubscribe':True,'canPublishData':False},
                 sub=peer, name=name)
    return {'url':settings.LIVEKIT_URL,'token':token}


def close(pk):
    if settings.LIVEKIT_URL:
        try:
            rpc('DeleteRoom', {'room':room_name(pk)})
        except (OSError, ValueError):
            log.warning('Media room cleanup deferred for %s',pk)


def reconcile():
    """Retry failed deletions, including after an interrupted shutdown."""
    import uuid
    from .models import Session
    try:
        for room in rpc('ListRooms',{}).get('rooms',[]):
            name = room['name']
            if not name.startswith('ggaze-'):
                continue
            try:
                pk = uuid.UUID(name[6:])
            except ValueError:
                continue
            if Session.objects.filter(pk=pk,status__in=['ended','cancelled']).exists():
                close(pk)
    except (OSError, ValueError):
        log.warning('Could not check LiveKit rooms')
