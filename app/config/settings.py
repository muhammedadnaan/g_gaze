from pathlib import Path
import os, json
from dotenv import load_dotenv
BASE_DIR=Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR/'.env')
DEBUG=os.getenv('DEBUG','1')=='1'
SECRET_KEY=os.getenv('SECRET_KEY','development-only-change-before-deployment')
if not DEBUG and SECRET_KEY=='development-only-change-before-deployment':
    raise RuntimeError('Set a unique SECRET_KEY for deployment')
ALLOWED_HOSTS=os.getenv('ALLOWED_HOSTS','localhost,127.0.0.1,testserver').split(',')
CSRF_TRUSTED_ORIGINS=[s for s in os.getenv('CSRF_TRUSTED_ORIGINS','').split(',') if s]
INSTALLED_APPS=['daphne','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','channels','classroom']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF='config.urls'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
ASGI_APPLICATION='config.asgi.application'
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3','OPTIONS':{'timeout':30,'transaction_mode':'IMMEDIATE'}}}
REDIS_URL=os.getenv('REDIS_URL','')
CHANNEL_LAYERS={'default':{'BACKEND':'channels_redis.core.RedisChannelLayer','CONFIG':{'hosts':[REDIS_URL]}}} if REDIS_URL else {'default':{'BACKEND':'channels.layers.InMemoryChannelLayer'}}
AUTH_PASSWORD_VALIDATORS=[{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE='en-us'
TIME_ZONE=os.getenv('TIME_ZONE','Asia/Kolkata')
USE_I18N=True
USE_TZ=True
STATIC_URL='/static/'
STATICFILES_DIRS=[BASE_DIR/'static']
STATIC_ROOT=BASE_DIR/'staticfiles'
MEDIA_ROOT=BASE_DIR/'media'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='/login/'
LOGIN_REDIRECT_URL='/'
LOGOUT_REDIRECT_URL='/login/'
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SECURE=not DEBUG
CSRF_COOKIE_SECURE=not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF=True
X_FRAME_OPTIONS='DENY'
DATA_UPLOAD_MAX_MEMORY_SIZE=6*1024*1024
TEACHER_KEYS={'MCA':os.getenv('MCA_TEACHER_KEY',''),'MBA':os.getenv('MBA_TEACHER_KEY','')}
EMAIL_BACKEND=os.getenv('EMAIL_BACKEND','django.core.mail.backends.console.EmailBackend')
EMAIL_HOST=os.getenv('EMAIL_HOST','smtp.gmail.com')
EMAIL_PORT=int(os.getenv('EMAIL_PORT','587'))
EMAIL_USE_TLS=os.getenv('EMAIL_USE_TLS','1')=='1'
EMAIL_HOST_USER=os.getenv('EMAIL_HOST_USER','')
EMAIL_HOST_PASSWORD=os.getenv('EMAIL_HOST_PASSWORD','')
DEFAULT_FROM_EMAIL=os.getenv('DEFAULT_FROM_EMAIL',EMAIL_HOST_USER or 'classroom@localhost')
EMAIL_TIMEOUT=15
PUBLIC_BASE_URL=os.getenv('PUBLIC_BASE_URL','http://127.0.0.1:8000').rstrip('/')
ICE_SERVERS=json.loads(os.getenv('ICE_SERVERS','[{"urls":"stun:stun.l.google.com:19302"}]'))
FACE_COSINE_THRESHOLD=float(os.getenv('FACE_COSINE_THRESHOLD','0.55'))
EMAIL_AUTOSEND=os.getenv('EMAIL_AUTOSEND','1')=='1'
RELAY_ENABLED=os.getenv('RELAY_ENABLED','1')=='1'

import mimetypes
mimetypes.add_type('text/javascript', '.mjs')
MIDDLEWARE.append('classroom.session_state.RefreshSessions')

RESTRICT_STUDENT_EMAIL = os.getenv('RESTRICT_STUDENT_EMAIL','0') == '1'
ALLOWED_STUDENT_DOMAINS = {d.strip().lower() for d in os.getenv('ALLOWED_STUDENT_DOMAINS','').split(',') if d.strip()}

# run.py supplies the local service configuration to its children.
LIVEKIT_URL = os.getenv('LIVEKIT_URL', '').strip()
LIVEKIT_API_URL = os.getenv('LIVEKIT_API_URL', '').strip()
LIVEKIT_API_KEY = os.getenv('LIVEKIT_API_KEY', '')
LIVEKIT_API_SECRET = os.getenv('LIVEKIT_API_SECRET', '')
if LIVEKIT_URL and (not LIVEKIT_API_KEY or len(LIVEKIT_API_SECRET)<32 or not LIVEKIT_API_URL):
    raise RuntimeError('Configure the LiveKit API endpoint, key and secret together.')
