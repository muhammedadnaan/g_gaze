"""Run browser smoke tests against a disposable copy, never the user's database."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

source=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gaze-smoke-') as temporary:
    project=Path(temporary)/'g_gaze'
    shutil.copytree(source,project,ignore=shutil.ignore_patterns('venv','.venv','node_modules','.env','db.sqlite3','media','__pycache__','staticfiles'))
    env=os.environ.copy();env.update(DEBUG='1',SECRET_KEY='isolated-smoke-test-key',ALLOWED_HOSTS='127.0.0.1,localhost',REDIS_URL='',EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def manage(*args):subprocess.run([sys.executable,'manage.py',*args],cwd=project,env=env,check=True)
    manage('migrate','--noinput')
    if os.getenv('GAZE_VISION_FIXTURES'):shutil.copy(Path(os.environ['GAZE_VISION_FIXTURES'])/'right_hands.jpg',project/'static/test-hand.jpg')
    manage('shell','-c',"from classroom.tests import fixtures; fixtures(); from django.contrib.auth.models import User; from classroom.models import Profile; u=User.objects.create_user('student_two',password='Classroom!Test42',email='student_two@example.com'); Profile.objects.create(user=u,role='student',department='MCA',semester=1)")
    if os.getenv('GAZE_VISION_FIXTURES'):
        manage('shell','-c',"import os; from pathlib import Path; from django.core.files.base import ContentFile; from classroom.models import Profile; raw=(Path(os.environ['GAZE_VISION_FIXTURES'])/'astronaut.png').read_bytes(); [p.photo.save('reference.png',ContentFile(raw)) for p in Profile.objects.filter(role='student',department='MCA',semester=1)]")
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}';env['GAZE_TEST_BASE_URL']=base
    env.setdefault('GAZE_QA_DIR',temporary)
    if os.getenv('GAZE_VISION_FIXTURES'):env['GAZE_TEST_VIDEO']=str(Path(os.environ['GAZE_VISION_FIXTURES'])/'face.y4m')
    hub_test=os.getenv('GAZE_BROWSER_SCRIPT')=='hub.cjs'
    for key in ('LIVEKIT_URL','LIVEKIT_API_URL','LIVEKIT_API_KEY','LIVEKIT_API_SECRET'):
        env.pop(key,None)
    env['GGAZE_MEDIA']='hub' if hub_test else 'legacy'
    bind=f'127.0.0.1:{port}'
    command=['run.py','--bind',bind] if hub_test else ['manage.py','runserver',bind,'--noreload']
    with (Path(temporary)/'server.log').open('w+') as log:
        server=subprocess.Popen([sys.executable,*command],cwd=project,env=env,stdout=log,stderr=log)
        try:
            ready=False
            for _ in range(360 if hub_test else 60):
                if server.poll() is not None:break
                try:urllib.request.urlopen(base+'/login/',timeout=1);ready=True;break
                except Exception:time.sleep(.25)
            if not ready:raise RuntimeError('Test server did not start')
            result=subprocess.run(['node',str(source/'scripts'/os.getenv('GAZE_BROWSER_SCRIPT','browser_smoke.cjs'))],cwd=source,env=env,timeout=240)
            if result.returncode:raise RuntimeError('Browser smoke test failed')
        except Exception:
            if not hub_test:
                log.seek(0);print(log.read())
            raise
        finally:server.terminate();server.wait(timeout=50)
