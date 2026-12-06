import json
import mimetypes
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
import config
import knowledge
from config import Problem

TOKEN = secrets.token_urlsafe(32)
BUSY = threading.BoundedSemaphore(1)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, status, body, content_type='application/json; charset=utf-8'):
        raw = json.dumps(body, ensure_ascii=False).encode() if isinstance(body, dict) else body
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def guard(self):
        hosts = {f'{host}:{port}' for host in ('localhost', '127.0.0.1') for port in (config.PORT, 5173)}
        if self.headers.get('Host') not in hosts:
            raise Problem('อนุญาตเฉพาะ localhost', 403)
        origin = self.headers.get('Origin')
        if origin and origin not in {'http://' + host for host in hosts}:
            raise Problem('ไม่อนุญาตการเรียกจากเว็บไซต์อื่น', 403)
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            raise Problem('ไม่อนุญาตการเรียกจากเว็บไซต์อื่น', 403)

    def do_GET(self):
        try:
            self.guard()
            path = urlsplit(self.path).path
            if path == '/api/admin/session':
                return self.send(200, {'token': TOKEN, 'configured': bool(config.API_KEY), 'count': len(knowledge.documents())})
            if path.startswith('/api/'):
                raise Problem('ไม่พบ API', 404)
            root = (config.ROOT / 'dist').resolve()
            file = root / 'index.html' if path in ('/', '/admin', '/admin/') else (root / unquote(path).lstrip('/')).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                raise Problem('ไม่พบหน้าเว็บ กรุณา build หน้าบ้านก่อน', 404)
            self.send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        except Problem as error:
            self.send(error.status, {'error': str(error)})

    def do_POST(self):
        acquired = False
        try:
            self.connection.settimeout(30)
            self.guard()
            path = urlsplit(self.path).path
            if path not in ('/api/upload', '/api/chat'):
                raise Problem('ไม่พบ API', 404)
            if path == '/api/upload' and not secrets.compare_digest(self.headers.get('X-Admin-Token', ''), TOKEN):
                raise Problem('กรุณารีเฟรชหน้าหลังบ้าน', 403)
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise Problem('ต้องส่ง JSON', 415)
            try:
                size = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                raise Problem('ขนาดคำขอไม่ถูกต้อง') from None
            limit = config.MAX_FILE * 4 // 3 + 4096 if path == '/api/upload' else 12000
            if size <= 0 or size > limit:
                raise Problem('คำขอมีขนาดเกินกำหนด', 413)
            try:
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError()
            except (ValueError, UnicodeDecodeError):
                raise Problem('JSON ไม่ถูกต้อง') from None
            acquired = BUSY.acquire(blocking=False)
            if not acquired:
                raise Problem('ระบบกำลังประมวลผล กรุณารอสักครู่แล้วลองใหม่', 429)
            result = knowledge.upload(data.get('name'), data.get('file')) if path == '/api/upload' else knowledge.chat(data.get('question'))
            self.send(200, result)
        except Problem as error:
            self.send(error.status, {'error': str(error)})
        except Exception:
            self.send(500, {'error': 'ระบบประมวลผลไม่สำเร็จ กรุณาลองใหม่ ข้อมูลเดิมยังอยู่'})
        finally:
            if acquired:
                BUSY.release()

if __name__ == '__main__':
    knowledge.documents()
    print(f'Website: http://127.0.0.1:{config.PORT}/')
    print(f'Upload: http://127.0.0.1:{config.PORT}/admin')
    print('Gemini key configured:', bool(config.API_KEY))
    ThreadingHTTPServer(('127.0.0.1', config.PORT), Handler).serve_forever()
