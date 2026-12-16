from datetime import timedelta
from django.db.models.functions import Coalesce
from django.utils import timezone
from .models import Session

def close_abandoned():
    now = timezone.now()
    latest = Coalesce('host_seen_at', 'started_at', 'scheduled_at')
    from .participation import expire
    cutoff = now-timedelta(minutes=30)
    stale = Session.objects.filter(status='started').annotate(last_contact=latest).filter(last_contact__lte=cutoff)
    for pk in list(stale.values_list('pk',flat=True)):
        expire(pk, cutoff)

class RefreshSessions:
    def __init__(self,get_response):
        self.get_response=get_response

    def __call__(self,request):
        if request.user.is_authenticated and not request.path.startswith('/static/'):
            close_abandoned()
        return self.get_response(request)
