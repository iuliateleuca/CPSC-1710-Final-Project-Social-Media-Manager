"""End to end: upload -> review -> approve -> render -> download, over real HTTP.

Whisper is replaced by a fixed transcript so the test runs anywhere with ffmpeg.
The test video is 12 s: a tone with silence from 3 s to 5 s.
"""
import json, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


def words(*ws):
    return [dict(word=w, start=a, end=b) for w, a, b in ws]


FAKE = [dict(words=words(
    ('So', .2, .5), ('um', 1.0, 1.3), ('these', 1.35, 1.7), ('just', 1.7, 2.0), ('came', 2.0, 2.3), ('in', 2.3, 2.6), ('today.', 2.6, 3.0),
    ('So', 5.2, 5.5), ('these', 5.5, 5.8), ('just', 5.8, 6.1), ('came', 6.1, 6.4), ('in', 6.4, 6.7), ('today.', 6.7, 7.0),
    ('They', 8.0, 8.3), ('are', 8.3, 8.5), ('you', 8.6, 8.8), ('know', 8.8, 9.0), ('great.', 9.0, 9.4)))]


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


@pytest.fixture(scope='module')
def server(tmp_path_factory):
    d = tmp_path_factory.mktemp('srv')
    video = d / 'in.mp4'
    subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
                    '-f', 'lavfi', '-i', 'testsrc=size=640x360:rate=30:duration=12',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=12',
                    '-af', "volume=enable='between(t,3,5)':volume=0", '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(video)], check=True)
    app.transcribe = lambda folder: FAKE
    srv = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
    srv.storage = str(d)
    srv.address = f'127.0.0.1:{srv.server_port}'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, video
    srv.shutdown()


def call(srv, path, data=None, headers=None):
    req = urllib.request.Request(f'http://{srv.address}{path}', data=data, headers=headers or {})
    return urllib.request.urlopen(req)


def wait(srv, key, want):
    for _ in range(200):
        s = json.loads(call(srv, f'/status/{key}').read())
        if s['state'] in want:
            return s
        time.sleep(.3)
    raise AssertionError(s)


def test_full_flow_cuts_only_what_is_approved(server):
    srv, video = server
    token = re.search(r"'X-Studio':'([0-9a-f]+)'", call(srv, '/').read().decode()).group(1)
    key = call(srv, '/upload', video.read_bytes(), {'X-Studio': token}).read().decode()
    s = wait(srv, key, {'review', 'failed'})
    assert s['state'] == 'review', s
    by_kind = {}
    for p in s['proposals']:
        by_kind.setdefault(p['kind'], []).append(p)
    assert set(by_kind) == {'filler', 'pause', 'repeat', 'soft_filler'}
    assert by_kind['soft_filler'][0]['checked'] is False

    # preview must support Range requests so the review screen can seek
    r = call(srv, f'/source/{key}', headers={'Range': 'bytes=0-99'})
    assert r.status == 206 and len(r.read()) == 100

    # approve ONLY the um
    um = by_kind['filler'][0]['id']
    body = json.dumps({'ids': [um], 'prompt': 'large gold captions'}).encode()
    call(srv, f'/render/{key}', body, {'X-Studio': token, 'Content-Type': 'application/json'})
    s = wait(srv, key, {'ready', 'review'})
    assert s['state'] == 'ready', s
    only_um = srv_video(srv, key)
    assert 11.0 < only_um < 11.9          # lost about the 0.3 s um, nothing else

    # change mind: approve everything checked by default, render again
    ids = [p['id'] for p in s['proposals'] if p['checked']]
    body = json.dumps({'ids': ids, 'prompt': ''}).encode()
    call(srv, f'/render/{key}', body, {'X-Studio': token, 'Content-Type': 'application/json'})
    s = wait(srv, key, {'ready', 'review'})
    assert s['state'] == 'ready', s
    assert s['cuts_applied'] == len(ids)
    assert srv_video(srv, key) < only_um - 3   # pause + repeated take gone too


def srv_video(srv, key):
    out = Path(srv.storage) / 'reel_test.mp4'
    out.write_bytes(call(srv, f'/video/{key}?1').read())
    return duration(out)


def test_render_rejects_missing_token(server):
    srv, _ = server
    with pytest.raises(urllib.error.HTTPError) as e:
        call(srv, '/upload', b'x', {})
    assert e.value.code == 403
