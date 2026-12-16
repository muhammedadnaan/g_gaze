from datetime import timedelta
import logging
import secrets
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction, IntegrityError
from django.http import Http404
from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from .forms import RegistrationForm
from .models import EmailCode


class Address(forms.Form):
    email = forms.EmailField()


class Code(forms.Form):
    code = forms.RegexField(r'^[0-9]{6}$', label='Six-digit code',
        widget=forms.TextInput(attrs={'autocomplete':'one-time-code','inputmode':'numeric','maxlength':6}))


def digest(row,code):
    return salted_hmac('g-gaze-email-code',f'{row.pk}/{code}',algorithm='sha256').hexdigest()


def send_code(request,email,role):
    now=timezone.now()
    if EmailCode.objects.filter(email=email,purpose=role,created__gt=now-timedelta(seconds=60)).exists():
        return False
    ip=request.META.get('REMOTE_ADDR','')
    for key,limit in [('address:'+email,6),('ip:'+ip,30)]:
        bucket='otp:'+salted_hmac('rate',key).hexdigest()
        cache.add(bucket,0,3600)
        if cache.incr(bucket)>limit:
            return False
    code=f'{secrets.randbelow(1000000):06d}'
    row=EmailCode(email=email,purpose=role)
    row.digest=digest(row,code)
    user=User.objects.filter(email__iexact=email,is_active=True).first()
    if role=='reset' and user:
        row.reset_token=default_token_generator.make_token(user)
    with transaction.atomic():
        EmailCode.objects.filter(created__lt=now-timedelta(minutes=25)).delete()
        EmailCode.objects.filter(email=email,purpose=role).delete()
        row.save()
    request.session['challenge_'+role]=str(row.pk)
    if role=='reset' and not user:
        return True
    try:
        if not settings.DEBUG and settings.EMAIL_BACKEND.endswith(('console.EmailBackend','locmem.EmailBackend','dummy.EmailBackend','filebased.EmailBackend')):
            raise RuntimeError('A delivery backend is required')
        action='reset your password' if role=='reset' else 'verify your email'
        if send_mail('G-Gaze verification',f'Use {code} to {action}. It expires in five minutes. Do not share this code.',
                     settings.DEFAULT_FROM_EMAIL,[email])!=1:
            raise RuntimeError('Delivery failed')
    except Exception as exc:
        logging.getLogger(__name__).warning('Verification email delivery failed (%s)',type(exc).__name__)
        if role!='reset':
            messages.error(request,'Email delivery failed. Retry in one minute or check your mail settings.')
    return True


@never_cache
def account(request,role):
    if role not in ('teacher','student','reset'):
        raise Http404
    if role != 'reset':
        request.session.pop('challenge_'+role,None)
        form=RegistrationForm(request.POST if request.method=='POST' else None,
                              request.FILES if request.method=='POST' else None,role=role)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user=form.save()
            except IntegrityError:
                form.add_error(None,'This account has already been registered.')
            else:
                login(request,user)
                return redirect('dashboard')
        return render(request,'registration/register.html',{'form':form,'role':role})
    reset=True
    key='challenge_'+role
    row=EmailCode.objects.filter(pk=request.session.get(key),purpose=role).first()
    data=request.POST if request.method=='POST' else None
    action=data.get('action') if data is not None else None
    if action=='restart':
        request.session.pop(key,None)
        return redirect(request.path)
    now=timezone.now()
    if row and row.verified and now-row.verified>=timedelta(minutes=15):
        row.delete()
        return redirect(request.path)
    if not row or (action=='resend' and not row.verified):
        form=Address({'email':row.email} if row else data)
        if form.is_valid():
            email=form.cleaned_data['email'].lower()
            try:
                if send_code(request,email,role):
                    return redirect(request.path)
                form.add_error(None,'Please wait before requesting another code.')
            except forms.ValidationError as exc:
                form.add_error('email',exc)
            except IntegrityError:
                form.add_error(None,'Please retry in a minute.')
        stage='email'
    elif not row.verified:
        stage='code'
        form=Code(data)
        if form.is_valid():
            with transaction.atomic():
                locked=EmailCode.objects.select_for_update().filter(pk=row.pk,verified=None).first()
                if locked and locked.attempts<5 and now-locked.created<timedelta(minutes=5):
                    locked.attempts+=1
                    if secrets.compare_digest(locked.digest,digest(locked,form.cleaned_data['code'])):
                        locked.verified=now
                        locked.digest=''
                    locked.save()
                    if locked.verified:
                        request.session.cycle_key()
                        return redirect(request.path)
            form.add_error('code','Invalid or expired code. Request a new code if needed.')
    else:
        stage='password'
        user=User.objects.filter(email__iexact=row.email,is_active=True).first()
        if not user or not default_token_generator.check_token(user,row.reset_token):
            request.session.pop(key,None)
            return redirect(request.path)
        form=SetPasswordForm(user,data)
        if form.is_valid():
            with transaction.atomic():
                if not EmailCode.objects.filter(pk=row.pk,verified__isnull=False).delete()[0]:
                    return redirect(request.path)
                form.save()
            request.session.pop(key,None)
            messages.success(request,'Password updated. Sign in again.')
            return redirect('login')
    return render(request,'registration/verify.html',dict(stage=stage,form=form,reset=reset,role=role))
