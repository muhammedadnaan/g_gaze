"""Manage the local media hub, Django server and notification worker."""
from pathlib import Path
import argparse
import os
import signal
import subprocess
import sys
import time
import tempfile
from dotenv import load_dotenv

if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--bind',default='127.0.0.1:8000');args=parser.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    for command in [('check',),('migrate','--check')]:
        if subprocess.run([sys.executable,'manage.py',*command]).returncode:
            sys.exit('Run python manage.py migrate, then try again.')
    load_dotenv()
    if os.getenv('LIVEKIT_URL') or os.getenv('GGAZE_MEDIA','hub')!='legacy':
        try:
            import jwt
        except ImportError:
            sys.exit('Install the updated project requirements with python -m pip install -r requirements.txt')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
    processes=[]
    private=tempfile.TemporaryDirectory(prefix='ggaze-')
    def stop(*_):
        for p in processes:
            if p.poll() is None:p.terminate()
    signal.signal(signal.SIGTERM,stop)
    try:
        if not os.getenv('LIVEKIT_URL') and os.getenv('GGAZE_MEDIA','hub')!='legacy':
            if args.bind.split(':')[0] not in ('localhost','127.0.0.1'):
                sys.exit('For other devices configure LIVEKIT_URL and HTTPS or use GGAZE_MEDIA=legacy.')
            from scripts.hub_server import launch
            launch(private.name,processes)
        print('Media:',os.getenv('LIVEKIT_URL') or 'legacy',flush=True)
        for command in [('runserver',args.bind,'--noreload'),('send_notifications','--watch')]:
            processes.append(subprocess.Popen([sys.executable,'manage.py',*command]))
        print('Classroom and email retries are running. Press Ctrl+C to stop.',flush=True)
        while all(p.poll() is None for p in processes):time.sleep(.5)
    except KeyboardInterrupt:pass
    finally:
        stop()
        for p in processes:
            try:p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        private.cleanup()
