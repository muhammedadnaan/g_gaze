"""Local, loopback-only LiveKit server for G-Gaze."""
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request

VERSION='1.14.0'
SHA='9e1e8fccab70d0b5c0c9a507e94d0935fa8aead7aeef9bb4140a1127a1af793b'


def binary():
    installed = shutil.which('livekit-server')
    if installed:
        return installed
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise SystemExit('Install livekit-server on PATH for this platform.')
    folder = Path(os.getenv('XDG_CACHE_HOME',Path.home()/'.cache'))/'g-gaze'/VERSION
    folder.mkdir(parents=True,exist_ok=True)
    target = folder/'livekit-server'
    if not target.exists():
        print('Downloading LiveKit Server '+VERSION+' from GitHub (first start only)',flush=True)
        url = f'https://github.com/livekit/livekit/releases/download/v{VERSION}/livekit_{VERSION}_linux_amd64.tar.gz'
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            archive=Path(tmp)/'release.tar.gz'
            with urllib.request.urlopen(url,timeout=60) as response, archive.open('wb') as output:
                shutil.copyfileobj(response,output)
            if hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA:
                raise SystemExit('LiveKit release checksum mismatch')
            with tarfile.open(archive) as release:
                exe=Path(tmp)/'livekit-server'
                with release.extractfile('livekit-server') as source, exe.open('wb') as output:
                    shutil.copyfileobj(source,output)
                exe.chmod(0o700)
                exe.replace(target)
    return str(target)


def launch(directory, processes):
    key='gg'+secrets.token_hex(12)
    secret=secrets.token_hex(32)
    config=Path(directory)/'livekit.yaml'
    config.write_text(json.dumps({
        'port':7880,'bind_addresses':['127.0.0.1'],
        'rtc':{'tcp_port':7881,'udp_port':7882,'enable_loopback_candidate':True,
               'node_ip':'127.0.0.1','ips':{'includes':['127.0.0.1/32']}},
        'room':{'auto_create':False},'keys':{key:secret}}))
    server=subprocess.Popen([binary(),'--config',str(config)])
    processes.append(server)
    api='http://127.0.0.1:7880'
    os.environ.update(LIVEKIT_URL='ws://127.0.0.1:7880',LIVEKIT_API_URL=api,
                      LIVEKIT_API_KEY=key,LIVEKIT_API_SECRET=secret)
    from classroom.hub import rpc
    for _ in range(60):
        if server.poll() is not None:
            break
        try:
            rpc('ListRooms',{})
            return
        except OSError:
            time.sleep(.2)
    raise SystemExit('LiveKit startup failed. Check ports 7880–7882.')
