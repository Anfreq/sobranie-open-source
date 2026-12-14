"""Статический сервер для E2E: отдаёт сборку и проксирует /api/auth-otp/* на мост к настоящей функции (e2e_otp_bridge.mjs)."""
import gzip, http.server, io, os, threading, urllib.request, urllib.error

def serve(port, directory, bridge_port, compress=False):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k): super().__init__(*a, directory=directory, **k)
        def log_message(self, *a): pass
        def send_head(self):
            path = self.translate_path(self.path.split('?')[0])
            if compress and os.path.isfile(path) and 'gzip' in (self.headers.get('Accept-Encoding') or '') and path.endswith(('.js', '.css', '.html', '.json')):
                data = gzip.compress(open(path, 'rb').read(), 6)
                self.send_response(200); self.send_header('Content-Type', self.guess_type(path))
                self.send_header('Content-Encoding', 'gzip'); self.send_header('Content-Length', str(len(data))); self.end_headers()
                return io.BytesIO(data)
            return super().send_head()
        def do_POST(self):
            if not self.path.startswith('/api/auth-otp/'):
                self.send_error(404); return
            n = int(self.headers.get('content-length') or 0); body = self.rfile.read(n) if n else b''
            req = urllib.request.Request(f'http://127.0.0.1:{bridge_port}{self.path}', data=body, method='POST')
            for h in ('Content-Type', 'Origin', 'Host'):
                if self.headers.get(h): req.add_header(h, self.headers.get(h))
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    code, out, ct = r.status, r.read(), r.headers.get('Content-Type', 'application/json')
            except urllib.error.HTTPError as e:
                code, out, ct = e.code, e.read(), e.headers.get('Content-Type', 'application/json')
            self.send_response(code); self.send_header('Content-Type', ct)
            self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
