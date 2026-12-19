"""Assemble the site at the repo root from the pipeline outputs (posters are rendered separately by poster.js)."""
import json, os, shutil, subprocess, re, sys
PL = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(PL)
src = open(PL+'/bake.py').read()
mus = eval(re.search(r'MUS = (\[\[.*?\]\]\])\n', src, re.S).group(1))
MUS = {f'{i:02d}': m for i, m in enumerate(mus)}
prog = json.load(open(PL+'/site/program.json'))
html = open(PL+'/site/index.tpl.html').read().replace('__PROG__', json.dumps(prog, ensure_ascii=False, separators=(',', ':'))).replace('__MUS__', json.dumps(MUS, separators=(',', ':')))
for d in ('js', 'data/ex', 'data/poster'): os.makedirs(f'{OUT}/{d}', exist_ok=True)
open(OUT+'/index.html', 'w').write(html)
subprocess.check_call(['sh', PL+'/web/build.sh', OUT+'/js'])
for f in ('char.json', 'char.bin'): shutil.copy(f'{PL}/out/{f}', f'{OUT}/data/{f}')
for i in range(23): shutil.copy(f'{PL}/out/ex/{i:02d}.bin', f'{OUT}/data/ex/{i:02d}.bin')
ver = str(int(os.path.getmtime(OUT+'/index.html')))
open(OUT+'/manifest.webmanifest', 'w').write(json.dumps({"name": "Lift Log", "short_name": "Lift Log", "start_url": "./", "scope": "./", "display": "standalone", "background_color": "#0a0c10", "theme_color": "#0a0c10", "icons": [{"src": "icon.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]}, indent=1))
open(OUT+'/sw.js', 'w').write("""// offline support: page is network-first, 3D data and code are cached after first use
const V='ll-%s';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(V).then(c=>c.addAll(['./','js/viewer.js','data/char.json','data/char.bin','icon.png']).catch(()=>{})))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
  const page=e.request.mode==='navigate'||u.pathname.endsWith('/')||u.pathname.endsWith('.html');
  e.respondWith(caches.open(V).then(async c=>{
    if(page){try{const r=await fetch(e.request);if(r.ok)c.put(e.request,r.clone());return r}catch(_){return (await c.match(e.request))||(await c.match('./'))||Response.error()}}
    const hit=await c.match(e.request);if(hit)return hit;const r=await fetch(e.request);if(r.ok)c.put(e.request,r.clone());return r}))});
""" % ver)
print('built', OUT, {d: len(os.listdir(f'{OUT}/{d}')) for d in ('js', 'data/ex', 'data/poster')})
