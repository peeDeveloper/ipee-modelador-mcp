# Serviço HTTP do acabamento: POST /blender recebe o pacote, GET /blender/<id> acompanha e entrega. O Blender roda em outro processo, um pedido por vez
import json, os, queue, secrets, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AQUI, PASTA, fila, tarefas = os.path.dirname(os.path.abspath(__file__)), tempfile.mkdtemp(), queue.Queue(10), {}
arq = lambda i, t: os.path.join(PASTA, i + t)


def apagar(*a):
    for f in a:
        if os.path.exists(f): os.remove(f)


def memoria(pid):
    with open(f'/proc/{pid}/status') as f: return next(int(l.split()[1]) // 1024 for l in f if l.startswith('RssAnon'))


def trabalhar():
    p, usos = None, 0
    while True:
        i = fila.get(); t = tarefas[i]; t['fila'] = False
        try:
            if not p or p.poll() is not None: p = subprocess.Popen([sys.executable, os.path.join(AQUI, 'acabamento.py'), '--servir'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); usos = 0
            limite = threading.Timer(900, p.kill); limite.start(); p.stdin.write(f"{arq(i, '.e')} {arq(i, '.s')}\n"); p.stdin.flush(); fim = None
            for l in p.stdout:
                if not l.startswith('@ '): continue
                k, _, v = l[2:].strip().partition(' ')
                if k == 'PASSO': t['passo'] = float(v)
                elif k in ('OK', 'ERRO'): fim = (k, v); break
            limite.cancel(); usos += 1
            if fim and fim[0] == 'OK': t['pronto'] = True
            else: t['erro'] = fim[1] if fim else 'O Blender parou: modelo pesado demais para este servidor'
            if p.poll() is None and (usos >= 25 or memoria(p.pid) > 260): p.kill(); p.wait()
        except Exception as e: t['erro'] = str(e); p and p.kill()
        apagar(arq(i, '.e'))
        for k in [k for k, x in tarefas.items() if time.time() - x['t'] > 1800]: apagar(arq(k, '.s'), arq(k, '.e')); tarefas.pop(k)


class Rota(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def manda(self, st, o):
        b = o if isinstance(o, bytes) else json.dumps(o).encode(); self.send_response(st); self.send_header('content-type', 'application/octet-stream' if isinstance(o, bytes) else 'application/json'); self.send_header('content-length', str(len(b))); self.end_headers()
        if self.command != 'HEAD': self.wfile.write(b)
    def corpo(self, maximo=4e7):
        if 'chunked' not in (self.headers.get('transfer-encoding') or ''):
            n = int(self.headers.get('content-length') or 0); return self.rfile.read(n) if n < maximo else None
        l, t = [], 0
        while n := int(self.rfile.readline().split(b';')[0], 16):
            t += n
            if t > maximo: return None
            l.append(self.rfile.read(n)); self.rfile.readline()
        self.rfile.readline(); return b''.join(l)
    def do_GET(self):
        p = self.path.split('?')[0].rstrip('/')
        if p in ('', '/saude', '/blender'): return self.manda(200, {'ok': True, 'fila': fila.qsize()})
        t = tarefas.get(p.split('/')[-1]) if p.startswith('/blender/') else None; i = p.split('/')[-1]
        if not t: return self.manda(404, {'erro': 'Pedido não encontrado'})
        if t.get('erro'): return self.manda(200, {'erro': t['erro']})
        if t.get('pronto'):
            with open(arq(i, '.s'), 'rb') as f: return self.manda(200, f.read())
        self.manda(200, {'id': i, 'passo': t['passo'], 'fila': 1 + sum(1 for x in tarefas.values() if x['fila'] and x['t'] < t['t']) if t['fila'] else 0})
    do_HEAD = do_GET
    def do_POST(self):
        b = self.corpo() if self.path.rstrip('/') == '/blender' else None
        if not b or b[:4] != b'iPB1': self.close_connection = True; return self.manda(400, {'erro': 'Envie a /blender um pacote do iPee Modelador de até 40 MB'})
        i = secrets.token_hex(12)
        with open(arq(i, '.e'), 'wb') as f: f.write(b)
        tarefas[i] = {'t': time.time(), 'passo': 0, 'fila': True}
        try: fila.put_nowait(i)
        except queue.Full: tarefas.pop(i); apagar(arq(i, '.e')); return self.manda(503, {'erro': 'O Blender está com muitos pedidos'})
        self.manda(202, {'id': i, 'passo': 0, 'fila': fila.qsize()})


threading.Thread(target=trabalhar, daemon=True).start()
porta = int(os.environ.get('PORT', 8790)); print(f'Acabamento com Blender em http://localhost:{porta}', flush=True); ThreadingHTTPServer(('', porta), Rota).serve_forever()
