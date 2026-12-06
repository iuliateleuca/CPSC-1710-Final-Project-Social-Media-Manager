import json, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time, webbrowser
from takes import propose, merge_cuts
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)
jobs = {}                 # key -> job dict; keys starting with "_" stay on the server
gate = threading.Lock()   # one heavy job (analysis or render) at a time
FPS = 30

# Whisper tends to leave "um" and "uh" out of transcripts. A prompt full of them nudges it to keep them.
FILLER_PROMPT = "Umm, so, uh, these just came in... um, I mean, you know, hmm, they're really good."


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True)


def report(step, e):
    """Print the real reason to the Terminal; the browser only gets a short message."""
    detail = (getattr(e, 'stderr', '') or '').strip()[-1500:]
    print(f"[cutroom] {step} failed: {e!r}", file=sys.stderr)
    if detail:
        print(detail, file=sys.stderr)


def stamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


NAMED_COLORS = {'white': 'FFFFFF', 'gold': 'FFCA50', 'teal': '30C9C7', 'lime': 'BCF570', 'yellow': 'FFE600', 'red': 'FF3B30',
                'blue': '3B82FF', 'pink': 'FF6EB4', 'orange': 'FF9500', 'purple': 'A855F7', 'green': '34C759', 'cyan': '22D3EE',
                'black': '000000'}


def caption_style(prompt):
    """Caption look from free text: any color name above or a #rrggbb code (the last one wins), plus 'large'."""
    p = prompt.lower()
    found = [(m.start(), v, k) for k, v in NAMED_COLORS.items() for m in re.finditer(r'\b%s\b' % k, p)]
    found += [(m.start(), m.group(1).upper(), '#' + m.group(1).upper()) for m in re.finditer(r'#([0-9a-f]{6})\b', p)]
    _, rgb, name = max(found) if found else (0, 'FFFFFF', 'white')
    bgr = rgb[4:6] + rgb[2:4] + rgb[0:2]
    large = bool(re.search(r'\b(large|big|oversized)\b', p))
    label = f"{'Large' if large else 'Regular'} {name} captions"
    style = f"FontName=Arial,FontSize={17 if large else 12},PrimaryColour=&H00{bgr},Bold=1,Outline=1,MarginV=60"
    return label, style


def transcribe(folder):
    """Word-level transcript of folder/source.wav. Returns Whisper's list of segments."""
    lang = os.environ.get('CUTROOM_LANGUAGE', 'en')   # set CUTROOM_LANGUAGE= (empty) to auto-detect
    cmd = ['whisper', 'source.wav', '--model', 'turbo',
           '--model_dir', os.environ.get('REELS_MODELS', str(Path.home() / '.cache' / 'whisper')),
           '--fp16', 'False', '--threads', '4', '--word_timestamps', 'True', '--output_format', 'json']
    if lang:
        cmd += ['--language', lang]
    if lang == 'en':
        cmd += ['--initial_prompt', FILLER_PROMPT]
    run(*cmd, cwd=folder)
    return json.loads((folder / 'source.json').read_text())['segments']


def analyze(key, folder):
    """Step 1: find everything that COULD be cut. Nothing is cut yet."""
    job = jobs[key]
    try:
        common = ['ffmpeg', '-nostdin', '-hide_banner', '-y']
        job['status'] = 'Finding pauses'
        log = run(*common, '-i', 'input', '-map', '0:a:0', '-af', 'silencedetect=n=-38dB:d=0.85', '-f', 'null', '-', cwd=folder).stderr
        starts = re.findall(r'silence_start: ([\d.]+)', log)
        ends = re.findall(r'silence_end: ([\d.]+)', log)
        job['status'] = 'Listening for ums, uhs and repeated takes'
        run(*common, '-i', 'input', '-map', '0:a:0', '-ac', '1', '-ar', '16000', 'source.wav', cwd=folder)
        segments = transcribe(folder)
        job['_words'] = [w for s in segments for w in s.get('words', [])]
        job['transcript'] = ' '.join(w['word'].strip() for w in job['_words'])
        job['words'] = [[w['word'].strip(), round(w['start'], 2), round(w['end'], 2)] for w in job['_words']]
        print('[cutroom] heard:', job['transcript'], file=sys.stderr)
        job['proposals'] = propose(segments, [(float(a), float(b)) for a, b in zip(starts, ends)])
        job['status'] = 'Making a preview'
        run(*common, '-i', 'input', '-map', '0:v:0', '-map', '0:a:0', '-vf', 'scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2', '-c:v', 'libx264', '-preset', 'veryfast',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', 'preview.mp4', cwd=folder)
        job.update(state='review', status=f"Review {len(job['proposals'])} suggested cuts")
    except Exception as e:
        report('finding cuts', e)
        job.update(state='failed', error=str(e) if isinstance(e, ValueError) else 'Processing failed. Choose a readable video with a speech track.')
        shutil.rmtree(folder, ignore_errors=True)
    finally:
        for name in ('source.wav', 'source.json'):
            (folder / name).unlink(missing_ok=True)
        gate.release()


def render(key, folder, ids, prompt, extra=()):
    """Step 2: cut ONLY what the owner approved, add captions, export the Reel."""
    job = jobs[key]
    try:
        common = ['ffmpeg', '-nostdin', '-hide_banner', '-y']
        items = job['proposals'] + [dict(id=10**6 + i, start=a, end=b) for i, (a, b) in enumerate(extra)]
        cuts = [(round(a * FPS) / FPS, round(b * FPS) / FPS) for a, b in merge_cuts(items, list(ids) + [i['id'] for i in items if i['id'] >= 10**6])]
        expr = '+'.join(f'gte(n,{round(a*FPS)})*lt(n,{round(b*FPS)})' for a, b in cuts) or '0'
        job['status'] = 'Preparing vertical cut'
        run(*common, '-i', 'input', '-map', '0:v:0', '-map', '0:a:0', '-vf',
            f"fps={FPS},select='not({expr})',setpts=N/({FPS}*TB),scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1",
            '-af', f"aresample=48000,asetnsamples=n=1600:p=0,aselect='not({expr})',asetpts=N/SR/TB",
            '-c:v', 'libx264', '-threads', '4', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', 'cut.mp4', cwd=folder)

        def mapped(t):
            return max(0, t - sum(max(0, min(b, t) - a) for a, b in cuts))

        def cut_away(w):
            mid = (w['start'] + w['end']) / 2
            return any(a <= mid < b for a, b in cuts)

        words = []
        for w in job['_words']:
            if cut_away(w):
                continue
            start, end = mapped(w['start']), mapped(w['end'])
            if end - start > .015:
                words.append(dict(word=w['word'], start=start, end=end))
        if not words:
            raise ValueError('No speech was recognized.')
        (folder / 'words.srt').write_text('\n\n'.join(
            f"{i}\n{stamp(w['start'])} --> {stamp(w['end'])}\n{w['word'].strip()}" for i, w in enumerate(words, 1)))
        job['status'] = 'Exporting MP4'
        job['caption_style'], style = caption_style(prompt)
        run(*common, '-i', 'cut.mp4', '-vf', f"subtitles=words.srt:force_style='{style}'", '-c:v', 'libx264', '-threads', '4',
            '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', 'reel.mp4', cwd=folder)
        job.update(state='ready', status='Ready', cuts_applied=len(ids) + len(extra), cuts_used=[[a, b] for a, b in cuts])
    except Exception as e:
        report('rendering', e)
        job.update(state='review', status='Render failed',
                   error=str(e) if isinstance(e, ValueError) else 'Rendering failed. Try again.')
    finally:
        for name in ('cut.mp4', 'words.srt'):
            (folder / name).unlink(missing_ok=True)
        gate.release()


class Handler(BaseHTTPRequestHandler):
    def sendbytes(self, data, mime):
        self.send_response(200); self.send_header('Content-Type', mime); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

    def sendfile(self, path, mime):
        """Serve a file with Range support so the browser can seek in the preview."""
        size = path.stat().st_size
        start, end, code = 0, size - 1, 200
        m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
        if m and (m[1] or m[2]):
            if m[1]:
                start = int(m[1]); end = min(int(m[2]), size - 1) if m[2] else size - 1
            else:
                start = max(0, size - int(m[2]))
            if start > end:
                return self.send_error(416)
            code = 206
        self.send_response(code)
        self.send_header('Content-Type', mime); self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(end - start + 1))
        if code == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with path.open('rb') as f:
                f.seek(start)
                left = end - start + 1
                while left:
                    chunk = f.read(min(left, 1048576))
                    if not chunk:
                        break
                    self.wfile.write(chunk); left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.headers.get('Host') != self.server.address: return self.send_error(403)
        path = self.path.split('?')[0]
        if path == '/': return self.sendbytes((ROOT / 'index.html').read_bytes().replace(b'__TOKEN__', TOKEN.encode()), 'text/html; charset=utf-8')
        parts = path.strip('/').split('/')
        if len(parts) != 2 or parts[1] not in jobs: return self.send_error(404)
        job = jobs[parts[1]]
        if parts[0] == 'status': return self.sendbytes(json.dumps({k: v for k, v in job.items() if not k.startswith('_')}).encode(), 'application/json')
        if parts[0] == 'source' and job['state'] in ('review', 'ready', 'working'):
            p = job['_folder'] / 'preview.mp4'
            return self.sendfile(p, 'video/mp4') if p.exists() else self.send_error(404)
        if parts[0] == 'video' and job['state'] == 'ready':
            return self.sendfile(job['_folder'] / 'reel.mp4', 'video/mp4')
        self.send_error(404)

    def do_POST(self):
        if self.headers.get('X-Studio') != TOKEN or self.headers.get('Host') != self.server.address: return self.send_error(403)
        try: size = int(self.headers.get('Content-Length', '0'))
        except ValueError: return self.send_error(400)
        if self.path == '/upload': return self.upload(size)
        parts = self.path.strip('/').split('/')
        if len(parts) == 2 and parts[0] == 'render' and parts[1] in jobs: return self.start_render(parts[1], size)
        if len(parts) == 2 and parts[0] == 'save' and parts[1] in jobs: return self.save(parts[1])
        self.send_error(404)

    def save(self, key):
        job = jobs[key]
        reel = job['_folder'] / 'reel.mp4'
        if job['state'] != 'ready' or not reel.exists(): return self.send_error(409)
        try:  # copy the finished Reel into Downloads (or CUTROOM_SAVE_DIR)
            dest = Path(os.environ.get('CUTROOM_SAVE_DIR') or Path.home() / 'Downloads')
            dest.mkdir(parents=True, exist_ok=True)
            target = dest / f"Cutroom-Reel-{time.strftime('%H%M%S')}.mp4"
            shutil.copy(reel, target)
        except OSError:
            return self.send_error(500)
        job['saved_to'] = str(target)
        self.sendbytes(json.dumps({'saved_to': str(target)}).encode(), 'application/json')

    def upload(self, size):
        if not 0 < size <= 2 * 1024**3: return self.send_error(413)
        if not gate.acquire(False): return self.send_error(409)
        for old in list(jobs):                      # one video at a time: drop the previous one
            shutil.rmtree(jobs.pop(old)['_folder'], ignore_errors=True)
        folder = Path(tempfile.mkdtemp(dir=self.server.storage))
        try:
            with (folder / 'input').open('wb') as f:
                while size:
                    chunk = self.rfile.read(min(size, 1048576))
                    if not chunk: raise IOError()
                    f.write(chunk); size -= len(chunk)
            key = secrets.token_hex(16)
            jobs[key] = dict(state='working', status='Queued', _folder=folder)
            threading.Thread(target=analyze, args=(key, folder), daemon=True).start()
        except Exception:
            gate.release(); shutil.rmtree(folder, ignore_errors=True); return self.send_error(400)
        self.sendbytes(key.encode(), 'text/plain')

    def start_render(self, key, size):
        job = jobs[key]
        if job['state'] not in ('review', 'ready'): return self.send_error(409)
        if not 0 < size <= 1_000_000: return self.send_error(413)
        try:
            body = json.loads(self.rfile.read(size))
            valid = {p['id'] for p in job['proposals']}
            ids = sorted({int(i) for i in body['ids']} & valid)
            prompt = str(body.get('prompt', ''))[:500]
            extra = [(float(a), float(b)) for a, b in list(body.get('extra', []))[:100] if 0 <= float(a) < float(b) <= float(a) + 30]
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        if not gate.acquire(False): return self.send_error(409)
        (job['_folder'] / 'reel.mp4').unlink(missing_ok=True)
        job.pop('error', None)
        job.update(state='working', status='Queued')
        threading.Thread(target=render, args=(key, job['_folder'], ids, prompt, extra), daemon=True).start()
        self.sendbytes(b'ok', 'text/plain')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as storage, ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('CUTROOM_PORT', '0'))), Handler) as server:
        server.storage = storage
        server.address = f'127.0.0.1:{server.server_port}'
        url = 'http://' + server.address
        print(url, flush=True)
        if not os.getenv('STUDIO_TEST'): webbrowser.open(url)
        server.serve_forever()
