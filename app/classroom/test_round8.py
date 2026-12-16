from unittest.mock import patch
import jwt
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from asgiref.sync import async_to_sync
from . import tests
from . import hub
from .models import Admission

config = override_settings(LIVEKIT_URL='ws://localhost:7880',LIVEKIT_API_URL='http://localhost:7880',
                           LIVEKIT_API_KEY='test',LIVEKIT_API_SECRET='x'*40)


@config
class HubGrants(SimpleTestCase):
    @patch('classroom.hub.rpc')
    def test_no_admin_grant(self, rpc):
        grant=hub.provision('abc','peer','Guest')
        rpc.assert_called_once()
        claims=jwt.decode(grant['token'],'x'*40,algorithms=['HS256'])
        self.assertEqual(claims['sub'],'peer')
        self.assertEqual(claims['video'],dict(room='ggaze-abc',roomJoin=True,canPublish=True,
            canSubscribe=True,canPublishData=False,canPublishSources=['camera','microphone']))
        self.assertLessEqual(claims['exp']-claims['nbf'],65)

    @patch('classroom.hub.rpc')
    def test_end_cleanup(self,rpc):
        from .services import emit
        emit('abc',{'kind':'status','status':'ended'})
        rpc.assert_called_once_with('DeleteRoom',{'room':'ggaze-abc'})


@config
class HubAdmission(TransactionTestCase):
    setUp=tests.SocketTests.setUp
    communicator=tests.SocketTests.communicator

    @patch('classroom.hub.rpc')
    def test_requires_admission_and_only_sends_own_credentials(self,rpc):
        async def run():
            h=self.communicator('teacher')
            s=self.communicator('student')
            await h.connect()
            await h.receive_json_from()
            await s.connect()
            student=await s.receive_json_from()
            await s.send_json_to({'kind':'hello'})
            self.assertEqual((await s.receive_json_from())['kind'],'blocked')
            rpc.assert_not_called()
            await Admission.objects.acreate(session=self.room,student=self.users['student'],state='admitted')
            await h.send_json_to({'kind':'hello'})
            await h.receive_json_from()
            await h.receive_json_from()
            await s.send_json_to({'kind':'hello'})
            ready=await s.receive_json_from()
            self.assertEqual(ready['mode'],'hub')
            claims=jwt.decode(ready['hub']['token'],'x'*40,algorithms=['HS256'])
            self.assertEqual(claims['sub'],student['peer'])
            self.assertEqual(claims['video']['room'],'ggaze-'+str(self.room.pk))
            self.assertNotIn('hub',await h.receive_json_from())
            await s.send_json_to({'kind':'signal','to':'x'*32,'signal':{}})
            await h.send_json_to({'kind':'mode','mode':'relay'})
            self.assertTrue(await h.receive_nothing(timeout=.15))
            await s.disconnect()
            await h.disconnect()
        async_to_sync(run)()
