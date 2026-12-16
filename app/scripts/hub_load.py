"""Optional local SFU test. Run with run.py stopped, livekit==1.3.0 installed."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import uuid

from livekit import rtc
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
from scripts.hub_server import launch
from classroom import hub


async def exercise(count):
    pk = uuid.uuid4()
    rooms = [rtc.Room() for _ in range(count)]
    received = [set() for _ in rooms]
    tasks = []

    async def read(track,index):
        video=track.kind==rtc.TrackKind.KIND_VIDEO
        frames=rtc.VideoStream(track) if video else rtc.AudioStream(track)
        try:
            async for _ in frames:
                received[index].add('video' if video else 'audio')
                break
        finally:
            await frames.aclose()

    async def join(i):
        room=rooms[i]
        @room.on('track_subscribed')
        def subscribed(track, publication, participant):
            tasks.append(asyncio.create_task(read(track,i)))
        config=hub.provision(pk,f'peer{i}',f'Local test {i}')
        await room.connect(config['url'],config['token'])
        return config

    try:
        await join(0)
        for first in range(1,count,5):
            await asyncio.gather(*(join(i) for i in range(first,min(first+5,count))))
        print('Connected',count,flush=True)
        pub=rooms[0].local_participant
        video=rtc.VideoSource(320,180)
        audio=rtc.AudioSource(48000,1)
        await pub.publish_track(rtc.LocalVideoTrack.create_video_track('camera',video),
            rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA,simulcast=False))
        await pub.publish_track(rtc.LocalAudioTrack.create_audio_track('speech',audio),
            rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE,dtx=False))
        for i in range(500):
            if i%5==0:
                video.capture_frame(rtc.VideoFrame(320,180,rtc.VideoBufferType.RGBA,
                    bytes([i%255,90,60,255])*(320*180)))
            await audio.capture_frame(rtc.AudioFrame.create(48000,1,480))
            await asyncio.sleep(.01)
            if all(len(s)==2 for s in received[1:]):
                break
        print('Receivers with both tracks decoded',sum(len(s)==2 for s in received),flush=True)
        assert all(len(s)==2 for s in received[1:])
        old=hub.provision(pk,'late','Late test')
        hub.close(pk)
        await asyncio.sleep(1)
        assert not any(r.isconnected() for r in rooms)
        late=rtc.Room()
        try:
            await late.connect(old['url'],old['token'])
        except rtc.ConnectError:
            print('PASS expired room rejected previously signed join',flush=True)
        else:
            await late.disconnect()
            raise AssertionError('Old token reopened ended room')
    finally:
        hub.close(pk)
        await asyncio.gather(*(r.disconnect() for r in rooms))
        await asyncio.gather(*tasks)


if __name__=='__main__':
    children=[]
    with tempfile.TemporaryDirectory() as directory:
        try:
            launch(directory,children)
            asyncio.run(asyncio.wait_for(exercise(int(sys.argv[1]) if len(sys.argv)>1 else 30),90))
        finally:
            for process in children:
                process.terminate()
                process.wait(timeout=15)
