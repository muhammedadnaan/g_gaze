from django.test import SimpleTestCase
from .hold import observe


class MotionTests(SimpleTestCase):
    def sequence(self, data):
        state = {}
        for i, (x, eye) in enumerate(data):
            state = observe(state, [x, 0, eye], 100 + i * .5)
        return bool(state.get('evidence'))

    def test_bad_first_pose(self):
        self.assertFalse(self.sequence([(.12,.3)] + [(0,.3)]*12))

    def test_blink_interrupted_or_too_long(self):
        for middle in [[.1, None], [.1]*4]:
            self.assertFalse(self.sequence([(0,x) for x in [.3,.3,*middle,.3]]))

    def test_natural_movement_without_landmarks(self):
        self.assertTrue(self.sequence([(x,None) for x in [0,.01,.08,.09]]))

    def test_blink_after_starting_with_closed_eyes(self):
        self.assertTrue(self.sequence([(0,x) for x in [.1,.3,.3,.1,.3]]))
