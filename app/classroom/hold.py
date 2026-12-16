from datetime import timedelta

def match_window(start, previous, now, matched):
    """Advance a run of matching camera samples using server receipt times."""
    if not matched:
        return None, False
    if start is None or previous is None or now - previous > timedelta(seconds=2):
        start = now
    return start, now - start >= timedelta(seconds=5)


def observe(previous, sample, at=None):
    """Use two consistent baseline poses and a time-bounded blink."""
    if not sample:
        return {}
    pose, eyes = sample[:2], sample[2]
    if not previous:
        return dict(origin=pose, eyes=eyes, moved=0)
    state = previous.copy()
    distance = sum((a-b)**2 for a,b in zip(state['origin'], pose))**.5
    if not state.get('anchored'):
        # A single noisy first detection must not make a still face look active.
        if distance > .065:
            return dict(origin=pose, eyes=eyes, moved=0)
        state['anchored'] = True
    state['moved'] = state['moved']+1 if distance > .065 else 0
    if state['moved'] >= 2:
        state['evidence'] = True

    # Store seconds as a number for the JSON state. Only an immediate reopening
    # counts. Missing landmarks or prolonged closure invalidate a pending blink.
    now = at if at is not None else state.get('last', 0) + .5
    state['last'] = now
    closed = state.pop('closed_at', None)
    baseline = state.get('eyes')
    if eyes and baseline:
        if eyes < baseline*.55:
            state['closed_at'] = now if closed is None else closed
        elif closed is not None and 0 < now-closed <= 1 and eyes > baseline*.85:
            state['evidence'] = True
        elif eyes > baseline:
            state['eyes'] = eyes
    elif eyes:
        state['eyes'] = eyes
    return state
