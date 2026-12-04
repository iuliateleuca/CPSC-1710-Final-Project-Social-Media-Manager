import json, os, re, secrets, shutil, subprocess, tempfile, threading, time, webbrowser
from takes import plan
from urllib.parse import unquote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)
jobs = {}
gate = threading.Lock()

def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True)

def stamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def caption_style(prompt):
    colors = {'white':'FFFFFF', 'gold':'50CAFF', 'teal':'C7C930', 'lime':'70F5BC'}
    matches = re.findall(r'\b(white|gold|teal|lime)\b', prompt.lower())
    color = matches[-1] if matches else 'white'
    large = bool(re.search(r'\b(large|big|oversized)\b', prompt.lower()))
    label = f"{'Large' if large else 'Regular'} {color} captions"
    style = f"FontName=Arial,FontSize={17 if large else 12},PrimaryColour=&H00{colors[color]},Bold=1,Outline=1,MarginV=60"
    return label, style

def edit(key, folder):
    job = jobs[key]
    try:
        common = ['ffmpeg','-nostdin','-hide_banner','-y']
        job['status'] = 'Finding pauses'
        log = run(*common,'-i','input','-vn','-af','silencedetect=n=-38dB:d=0.85','-f','null','-',cwd=folder).stderr
        starts = re.findall(r'silence_start: ([\d.]+)',log)
        ends = re.findall(r'silence_end: ([\d.]+)',log)
        job['status'] = 'Finding repeated takes and false starts'
        run(*common,'-i','input','-vn','-ac','1','-ar','16000','source.wav',cwd=folder)
        run('whisper','source.wav','--model','turbo','--model_dir',os.environ.get('REELS_MODELS', str(Path.home() / '.cache' / 'whisper')),'--fp16','False','--threads','4','--word_timestamps','True','--output_format','json',cwd=folder)
        segments=json.loads((folder/'source.json').read_text())['segments']
        cuts,job['removed']=plan(segments,[(float(a),float(b)) for a,b in zip(starts,ends)])
        cuts=[(round(a*30)/30,round(b*30)/30) for a,b in cuts]
        expr = '+'.join(f'gte(n,{round(a*30)})*lt(n,{round(b*30)})' for a,b in cuts) or '0'
        job['status'] = 'Preparing vertical cut'
        run(*common,'-i','input','-map','0:v:0','-map','0:a:0','-vf',f"fps=30,select='not({expr})',setpts=N/(30*TB),scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1",'-af',f"aresample=48000,asetnsamples=n=1600:p=0,aselect='not({expr})',asetpts=N/SR/TB",'-c:v','libx264','-threads','4','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','cut.mp4',cwd=folder)
        def mapped(t):
            return max(0,t-sum(max(0,min(b,t)-a) for a,b in cuts))
        words=[]
        for segment in segments:
            for w in segment.get('words',[]):
                start,end=mapped(w['start']),mapped(w['end'])
                if end-start>.015:
                    words.append(dict(word=w['word'],start=start,end=end))
        if not words: raise ValueError('No speech was recognized.')
        (folder/'words.srt').write_text('\n\n'.join(f"{i}\n{stamp(w['start'])} --> {stamp(w['end'])}\n{w['word'].strip()}" for i,w in enumerate(words,1)))
        job['status'] = 'Exporting MP4'
        job['caption_style'], style = caption_style(job['prompt'])
        run(*common,'-i','cut.mp4','-vf',f"subtitles=words.srt:force_style='{style}'",'-c:v','libx264','-threads','4','-preset','veryfast','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart','reel.mp4',cwd=folder)
        job['status']='Ready'
    except Exception as e:
        job.update(status='Failed',error=str(e) if isinstance(e,ValueError) else 'Processing failed. Choose a readable video with a speech track.')
    finally:
        for name in ('input','cut.mp4','source.wav','source.json','words.srt'): (folder/name).unlink(missing_ok=True)
        gate.release()

class Handler(BaseHTTPRequestHandler):
    def sendbytes(self, data, mime):
        self.send_response(200); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host') != self.server.address: return self.send_error(403)
        if self.path=='/': return self.sendbytes((ROOT/'index.html').read_bytes().replace(b'__TOKEN__',TOKEN.encode()),'text/html; charset=utf-8')
        parts=self.path.strip('/').split('/')
        if len(parts)!=2 or parts[1] not in jobs: return self.send_error(404)
        job=jobs[parts[1]]
        if parts[0]=='status': return self.sendbytes(json.dumps({k:v for k,v in job.items() if k!='folder'}).encode(),'application/json')
        if parts[0]=='video' and job['status']=='Ready':
            p=job['folder']/'reel.mp4'
            self.send_response(200); self.send_header('Content-Type','video/mp4'); self.send_header('Content-Length',str(p.stat().st_size)); self.end_headers()
            with p.open('rb') as f: shutil.copyfileobj(f,self.wfile)
        else: self.send_error(404)
    def do_POST(self):
        if self.path!='/upload' or self.headers.get('X-Studio')!=TOKEN or self.headers.get('Host')!=self.server.address: return self.send_error(403)
        try: size=int(self.headers.get('Content-Length','0'))
        except ValueError: return self.send_error(400)
        if not 0<size<=2*1024**3: return self.send_error(413)
        if not gate.acquire(False): return self.send_error(409)
        folder=Path(tempfile.mkdtemp(dir=self.server.storage))
        try:
            with (folder/'input').open('wb') as f:
                while size:
                    chunk=self.rfile.read(min(size,1048576))
                    if not chunk: raise IOError()
                    f.write(chunk); size-=len(chunk)
            key=secrets.token_hex(16)
            jobs[key]=dict(status='Queued',folder=folder,prompt=unquote(self.headers.get('X-Edit-Prompt',''))[:500])
            threading.Thread(target=edit,args=(key,folder),daemon=True).start()
        except Exception:
            gate.release(); shutil.rmtree(folder); return self.send_error(400)
        self.sendbytes(key.encode(),'text/plain')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as storage, ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('CUTROOM_PORT','0'))),Handler) as server:
        server.storage=storage
        server.address=f'127.0.0.1:{server.server_port}'
        url='http://'+server.address
        print(url,flush=True)
        if not os.getenv('STUDIO_TEST'): webbrowser.open(url)
        server.serve_forever()
