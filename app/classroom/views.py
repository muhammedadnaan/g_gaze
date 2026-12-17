from datetime import timedelta
from .services import schedule_changed, cancel_scheduled, invalidate_invitations
from .models import batch_year
from django.db.models import Q
from .participation import duration, finalize, time_label, verification_issue, meets_minimum
import json
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, F
from django.http import HttpResponseForbidden, JsonResponse, Http404
from django.shortcuts import render,redirect,get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.conf import settings
from .models import Profile,Subject,Session,Admission,Attendance,Notification,EmailDelivery,IdentityCheck
from .forms import SubjectForm,ScheduleForm
from .services import emit,queue_notifications

def teacher_only(view):
    @login_required
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        if not hasattr(request.user,'profile') or request.user.profile.role!='teacher':return HttpResponseForbidden('Teacher access only')
        return view(request,*args,**kwargs)
    return wrapped

def eligible(user,session):
    if not user.is_authenticated or not hasattr(user,'profile'):return False
    p=user.profile
    return session.subject.teacher_id==user.pk if p.role=='teacher' else (p.department==session.subject.department and p.semester==session.subject.semester and p.admission_year==session.subject.admission_year)

@login_required
def dashboard(request):
    if not hasattr(request.user,'profile'):return HttpResponseForbidden('This account has no classroom role.')
    p=request.user.profile
    if p.role=='teacher':
        return render(request,'classroom/teacher.html',{'semesters':range(1,5)})
    sessions = Session.objects.filter(subject__department=p.department, subject__semester=p.semester,subject__admission_year=p.admission_year).select_related('subject')
    history = request.user.eligible_sessions.filter(status='ended').select_related('subject').annotate(
        own_present=Exists(Attendance.objects.filter(session_id=OuterRef('pk'), student=request.user).exclude(method='manual-absent'))
    ).order_by('-ended_at')
    return render(request,'classroom/student.html',{'upcoming':sessions.filter(status__in=['scheduled','started']).order_by('scheduled_at'), 'history':history})

def batches(request,number):
    department=request.user.profile.department
    default=batch_year(number)
    years={default}
    years.update(Profile.objects.filter(role='student',department=department,semester=number,
        admission_year__isnull=False).values_list('admission_year',flat=True))
    years.update(Subject.objects.filter(department=department,semester=number).values_list('admission_year',flat=True))
    try:
        year=int(request.GET.get('year',default))
    except ValueError:
        raise Http404
    if year not in years:
        raise Http404
    return year,sorted(years,reverse=True)


@teacher_only
def semester(request,number):
    if number not in range(1,5):raise Http404
    year,years=batches(request,number)
    form=SubjectForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        subject,created=Subject.objects.get_or_create(teacher=request.user,department=request.user.profile.department,semester=number,admission_year=year,name=form.cleaned_data['name'])
        if subject.archived:
            subject.archived=False
            subject.save(update_fields=['archived'])
            created=True
        messages.success(request,'Subject created.' if created else 'This subject already exists.');return redirect(reverse('semester',args=[number])+f'?year={year}')
    return render(request,'classroom/semester.html',{'year':year,'years':years,'number':number,'form':form,'subjects':Subject.objects.filter(teacher=request.user,semester=number,admission_year=year,archived=False),'archived':Subject.objects.filter(teacher=request.user,semester=number,admission_year=year,archived=True)})

def schedule_conflict(request, room):
    # Caller holds the teacher row lock across this check and the save.
    same_start = Session.objects.filter(subject__teacher=request.user,
        scheduled_at=room.scheduled_at,status__in=['scheduled','started']).exclude(pk=room.pk)
    if same_start.filter(subject_id=room.subject_id,title__iexact=room.title).exists():
        messages.warning(request,'That class is already scheduled. No duplicate or extra invitation was created.')
        return True
    if same_start.exists():
        messages.warning(request,'Another class of yours starts at the same time. Please review your schedule.')
    return False


@teacher_only
def subject(request,pk):
    subject=get_object_or_404(Subject,pk=pk,teacher=request.user)
    if subject.archived and request.method=='POST':return HttpResponseForbidden()
    form=ScheduleForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            s=form.save(commit=False)
            s.subject=get_object_or_404(Subject.objects.select_for_update(),pk=subject.pk,archived=False)
            if schedule_conflict(request,s):
                return redirect('subject',pk=pk)
            s.invitation_due=timezone.now()+timedelta(seconds=10)
            s.save()
        messages.success(request,'Class scheduled. Edit within 10 seconds to include corrections in one invitation.');return redirect('subject',pk=pk)
    return render(request,'classroom/subject.html',{'subject':subject,'form':form,'classes':subject.classes.order_by('-scheduled_at')})

@teacher_only
@transaction.atomic
def rename_subject(request, pk):
    obj=get_object_or_404(Subject.objects.select_for_update(),pk=pk,teacher=request.user,archived=False)
    form=SubjectForm(request.POST if request.method=='POST' else None,instance=obj)
    if form.is_valid():
        duplicate=Subject.objects.filter(teacher=request.user,semester=obj.semester,
            admission_year=obj.admission_year,name__iexact=obj.name).exclude(pk=pk)
        if duplicate.exists():
            form.add_error('name','This subject name is already used in this batch.')
        else:
            if form.has_changed():
                form.save()
            return redirect('subject',pk=pk)
    return render(request,'classroom/edit.html',dict(subject=obj,form=form,title='Rename subject'))


@teacher_only
@transaction.atomic
def edit_class(request,room_id):
    User.objects.select_for_update().get(pk=request.user.pk)
    room=get_object_or_404(Session.objects.select_for_update(),pk=room_id,
        subject__teacher=request.user,subject__archived=False,status='scheduled')
    form=ScheduleForm(request.POST if request.method=='POST' else None,instance=room)
    if form.is_valid():
        if form.has_changed():
            if schedule_conflict(request,room):
                return redirect('edit_class',room_id=room_id)
            form.save()
            schedule_changed(room,'moved' if 'scheduled_at' in form.changed_data else 'updated')
            messages.success(request,'Changes saved.')
        return redirect('subject',pk=room.subject_id)
    return render(request,'classroom/edit.html',dict(subject=room.subject,form=form,title='Edit scheduled class'))


@require_POST
@teacher_only
@transaction.atomic
def cancel_class(request,room_id):
    room=get_object_or_404(Session.objects.select_for_update(),pk=room_id,
        subject__teacher=request.user,status='scheduled')
    cancel_scheduled(room)
    messages.success(request,'Class cancelled. Students will receive a cancellation email.')
    return redirect('subject',pk=room.subject_id)


@require_POST
@teacher_only
def delete_subject(request,pk):
    with transaction.atomic():
        subject=get_object_or_404(Subject.objects.select_for_update(),pk=pk,teacher=request.user)
        semester=subject.semester
        if subject.classes.filter(status='started').exists():
            messages.error(request,'End the live class before removing its subject.')
        elif subject.classes.exists():
            for room in subject.classes.select_for_update().filter(status='scheduled'):
                cancel_scheduled(room)
            subject.archived=True
            subject.save(update_fields=['archived'])
            messages.success(request,'Subject removed. Completed classes are available under Past subjects.')
        else:
            subject.delete()
            messages.success(request,'Subject deleted.')
    return redirect(reverse('semester',args=[semester])+f'?year={subject.admission_year}')

@teacher_only
def session_report(request,room_id):
    session=get_object_or_404(Session.objects.select_related('subject'),pk=room_id,subject__teacher=request.user,status__in=['started','ended'])
    students=Profile.objects.filter(user__eligible_sessions=session).select_related('user').annotate(
        present=Exists(Attendance.objects.filter(session=session,student_id=OuterRef('user_id')).exclude(method='manual-absent'))
    ).order_by('user__first_name','user__username')
    records={a.student_id:a for a in Attendance.objects.filter(session=session).select_related('approved_by')}
    admissions={a.student_id:a for a in Admission.objects.filter(session=session,state='admitted').prefetch_related('connections')}
    checks={c.student_id:c for c in IdentityCheck.objects.filter(session=session)}
    for student in students:
        uid=student.user_id
        student.record=records.get(uid)
        check=checks.get(uid)
        issue=verification_issue(session,check)
        student.check=issue or 'Verified'
        reasons=[]
        if uid not in admissions:
            reasons.append('No admission recorded')
        else:
            seconds,total=duration(session,admissions[uid],session.ended_at or timezone.now())
            student.time=time_label(seconds,total,session.minimum_percent)
            if issue:
                reasons.append(issue)
            if not total:
                reasons.append('Duration unavailable')
            elif not meets_minimum(seconds,total,session.minimum_percent):
                reasons.append(f'Below the {session.minimum_percent}% minimum')
        student.explanation=' · '.join(reasons) or 'No attendance mark recorded'
    return render(request,'classroom/session_report.html',{'session':session,'students':students})


@require_POST
@teacher_only
@transaction.atomic
def approve(request, room_id, student_id):
    room=get_object_or_404(Session.objects.select_for_update(),pk=room_id,
        status__in=['started','ended'],subject__teacher=request.user)
    get_object_or_404(room.roster,pk=student_id,profile__role='student')
    reason=request.POST.get('reason','').strip()
    mark=request.POST.get('mark','present')
    if mark not in ('present','absent') or not 1 <= len(reason) <= 500:
        return JsonResponse({'error':'Choose present or absent and enter a reason of 1–500 characters.'},status=400)
    # Keep an explicit absence so finalization cannot re-award attendance.
    Attendance.objects.update_or_create(session=room,student_id=student_id,
        defaults=dict(method='manual' if mark=='present' else 'manual-absent',
                      approved_by=request.user,reason=reason,confidence=0,verified_at=timezone.now()))
    return redirect('session_report',room_id=room.pk)

@login_required
def meeting(request,room_id):
    s=get_object_or_404(Session.objects.select_related('subject__teacher'),pk=room_id)
    if not eligible(request.user,s):return HttpResponseForbidden('This class is outside your assigned role, department, or semester.')
    host=s.subject.teacher_id==request.user.pk
    if s.ended_at or s.status in ('cancelled','ended'):
        return redirect('subject',pk=s.subject_id) if host else redirect('dashboard')
    config={'observer':not host and s.status=='started' and not s.roster.filter(pk=request.user.pk).exists(),'room':str(s.pk),'user':request.user.pk,'host':host,'name':request.user.first_name or request.user.username,'iceServers':settings.ICE_SERVERS,'status':s.status,'drawing':s.drawing_enabled if s.subject.teacher_id==request.user.pk else s.can_draw(request.user.pk),'mode':'hub' if settings.LIVEKIT_URL else s.media_mode,'relayEnabled':settings.RELAY_ENABLED,'boardVersion':s.board_version,'dashboard':'/'}
    return render(request,'classroom/meeting.html',{'session':s,'host':host,'config':config})

@require_POST
@teacher_only
def lifecycle(request,room_id,action):
    with transaction.atomic():
        s=get_object_or_404(Session.objects.select_for_update().select_related('subject'),pk=room_id,subject__teacher=request.user)
        if action in ('heartbeat','leave') and s.status=='started' and not s.ended_at:
            s.host_seen_at=timezone.now()
            s.save(update_fields=['host_seen_at'])
            return JsonResponse({'status':'started'})
        if action=='end' and s.status=='ended':
            return redirect('subject',pk=s.subject_id) if request.POST.get('from_subject') else JsonResponse({'status':'ended'})
        if action=='start' and s.status=='scheduled':
            invalidate_invitations(s)
            s.status='started';s.started_at=timezone.now();s.save();queue_notifications(s,'started')
        elif action=='end' and s.status=='started':
            s.status='ended';s.ended_at=timezone.now();s.drawing_enabled=False;s.drawing_exceptions=[];s.save();finalize(s)
        else:return JsonResponse({'error':'Invalid class transition.'},status=409)
        transaction.on_commit(lambda:emit(s.pk,{'kind':'status','status':s.status}))
    if request.POST.get('from_subject'):return redirect('subject',pk=s.subject_id)
    return JsonResponse({'status':s.status})

@require_POST
@login_required
def request_join(request,room_id):
    with transaction.atomic():
        s=get_object_or_404(Session.objects.select_for_update().select_related('subject'),pk=room_id)
        if not eligible(request.user,s) or request.user.profile.role!='student':return HttpResponseForbidden()
        if s.status!='started':return JsonResponse({'error':'The teacher has not started this class, or it has ended.'},status=409)
        admission,_=Admission.objects.get_or_create(session=s,student=request.user)
        if admission.state=='denied':return JsonResponse({'error':'Your join request was declined.'},status=403)
        transaction.on_commit(lambda:emit(s.pk,{'kind':'requests'}))
    return JsonResponse({'state':admission.state})

@require_POST
@teacher_only
def decide(request,room_id,student_id):
    with transaction.atomic():
        s=get_object_or_404(Session.objects.select_for_update().select_related('subject'),pk=room_id,subject__teacher=request.user,status='started')
        a=get_object_or_404(Admission,session=s,student_id=student_id,state='pending')
        state=request.POST.get('state')
        if state not in ['admitted','denied']:return JsonResponse({'error':'Invalid decision'},status=400)
        a.state=state;a.save()
        transaction.on_commit(lambda:emit(s.pk,{'kind':'admission','user':student_id,'state':state}))
    return JsonResponse({'state':state})

@login_required
def room_state(request,room_id):
    s=get_object_or_404(Session.objects.select_related('subject'),pk=room_id)
    if not eligible(request.user,s):return HttpResponseForbidden()
    data={'status':s.status,'mode':'hub' if settings.LIVEKIT_URL else s.media_mode,'drawing':s.drawing_enabled if s.subject.teacher_id==request.user.pk else s.can_draw(request.user.pk)}
    if s.subject.teacher_id==request.user.pk:
        data['requests']=[{'id':a.student_id,'name':a.student.first_name or a.student.username} for a in Admission.objects.filter(session=s,state='pending').select_related('student')]
        checks={c.student_id:c for c in IdentityCheck.objects.filter(session=s)}
        data['identity']=[]
        now=timezone.now()
        roster=set(s.roster.values_list('pk',flat=True))
        for a in Admission.objects.filter(session=s,state='admitted').select_related('student').prefetch_related('connections'):
            check=checks.get(a.student_id)
            seconds,_=duration(s,a,now)
            data['identity'].append(dict(id=a.student_id,name=a.student.first_name or a.student.username,
                marked=False, seconds=int(seconds), message='Learning only' if a.student_id not in roster else check.message if check else 'Waiting for camera',
                code=check.code if check else 'waiting'))
    else:
        data['observer']=s.status=='started' and not s.roster.filter(pk=request.user.pk).exists()
        data['state']=Admission.objects.filter(session=s,student=request.user).values_list('state',flat=True).first()
    return JsonResponse(data)

@teacher_only
def reports(request,number,subject_id=None):
    if number not in range(1,5):raise Http404
    year,years=batches(request,number)
    department=request.user.profile.department
    subjects=Subject.objects.filter(department=department,semester=number)
    title=f'Semester {number} • all subjects'
    if subject_id:
        subject=get_object_or_404(subjects,pk=subject_id,teacher=request.user)
        year=subject.admission_year
        subjects=subjects.filter(pk=subject.pk)
        title=subject.name
    conducted=Session.objects.filter(subject__in=subjects.filter(admission_year=year),status='ended')
    students=Profile.objects.filter(Q(role='student',department=department,semester=number,admission_year=year) |
        Q(user__eligible_sessions__in=conducted)).select_related('user').distinct()
    totals=dict(conducted.values('roster').annotate(n=Count('pk')).values_list('roster','n'))
    counts=dict(Attendance.objects.filter(session__in=conducted, session__roster=F('student_id')).exclude(method='manual-absent').values('student_id').annotate(n=Count('id')).values_list('student_id','n'))
    rows=[]
    for p in students:
        total=totals.get(p.user_id,0)
        n=counts.get(p.user_id,0)
        rows.append({'number':p.admission_number,'name':p.user.first_name or p.user.username,'attended':n,'total':total,'percentage':round(n/total*100,1) if total else None})
    return render(request,'classroom/reports.html',{'rows':rows,'title':title,'year':year,'years':[] if subject_id else years})


@require_POST
@login_required
def verify_student(request,room_id):
    from .hold import match_window, observe
    from django.core.cache import cache
    from .vision import decode_frame, verify_face, VisionError
    s=get_object_or_404(Session.objects.select_related('subject'),pk=room_id)
    def allowed():
        return eligible(request.user,s) and request.user.profile.role=='student' and s.status=='started' and Admission.objects.filter(session=s,student=request.user,state='admitted').exists()
    if not allowed():return HttpResponseForbidden('Admission required')
    if not s.roster.filter(pk=request.user.pk).exists():
        return JsonResponse({'processed':False,'observer':True})
    if IdentityCheck.objects.filter(session=s,student=request.user,code='verified').exists():
        return JsonResponse({'processed':True,'complete':True})
    if not cache.add(f'face-{s.pk}-{request.user.pk}',True,timeout=.35):return JsonResponse({'processed':False},status=429)
    sampled_at=timezone.now()
    similarity=None
    try:
        payload=json.loads(request.body)
        result=verify_face(decode_frame(payload.get('frame')),s,request.user)
        similarity=result['similarity']
        code='verified' if result['matched'] else 'not_matched'
        message='Present' if result['matched'] else 'Face does not match reference photo'
    except VisionError as exc:code,message=exc.code,exc.message
    except (ValueError,TypeError,AttributeError):code,message='invalid_frame','Camera frame could not be read'
    except Exception:
        import logging
        logging.getLogger(__name__).exception('Face verification failed')
        code,message='processing_error','Face check could not run. Check server diagnostics.'
    with transaction.atomic():
        s=Session.objects.select_for_update().select_related('subject').get(pk=s.pk)
        if not allowed():return HttpResponseForbidden('Class is no longer available')
        check, _ = IdentityCheck.objects.get_or_create(session=s, student=request.user)
        if check.code == 'verified':
            return JsonResponse({'processed': True, 'complete': True})
        if check.sample_at and sampled_at <= check.sample_at:
            return JsonResponse({'processed': True})
        previous = check.match_start
        check.match_start, held = match_window(previous, check.sample_at, sampled_at, code == 'verified')
        if previous != check.match_start or not check.match_start:
            check.motion = {}
        check.sample_at = sampled_at
        if code == 'verified':
            check.motion = observe(check.motion, result.get('motion'), sampled_at.timestamp())
            if held and check.motion.get('evidence'):
                message = 'Verified'
                check.motion = {}
            else:
                code = 'matching'
                message = 'Checking natural movement' if held else 'Matching identity'
        check.code, check.message, check.similarity = code, message[:250], similarity
        check.save()
    return JsonResponse({'processed':True,'complete':code=='verified'})

@require_POST
@teacher_only
def retry_email(request,pk):
    from .services import dispatch_async
    item=get_object_or_404(EmailDelivery,pk=pk,notification__session__subject__teacher=request.user)
    if item.status in ['failed','simulated']:
        item.status='pending';item.attempts=0;item.error='';item.save()
        dispatch_async([item.pk])
    return redirect('reports',number=item.notification.session.subject.semester)
