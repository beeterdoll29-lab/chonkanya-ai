"""Single-teacher LOCAL preview. Binds loopback only; not a production auth service."""
import base64
import csv
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from difflib import SequenceMatcher
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('CHONKANYA_DATA_DIR', ROOT / 'server' / 'data'))
PORT = int(os.environ.get('CHONKANYA_PORT', '8787'))
ADMIN_TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()
MAX_FILE = 10 * 1024 * 1024
NO_DATA = 'ไม่มีข้อมูลในเอกสารที่มีอยู่'

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash').strip()
SCHOOL_CONTACT = os.environ.get(
    'CHONKANYA_CONTACT',
    'กรุณาติดต่อโรงเรียนชลกันยานุกูล หรือดูจาก Website ของโรงเรียน'
).strip()


class Problem(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status


@contextmanager
def db():
    conn = sqlite3.connect(DATA / 'knowledge.sqlite3', timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize():
    (DATA / 'originals').mkdir(parents=True, exist_ok=True)
    with db() as conn:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS documents (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, sha TEXT NOT NULL,
          year INTEGER NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL,
          revision INTEGER NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL, approved_at TEXT, approval_note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS audit (
          id INTEGER PRIMARY KEY, document_id TEXT, action TEXT, at TEXT, detail TEXT
        );
        ''')


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def audit(conn, doc_id, action, detail=''):
    conn.execute('INSERT INTO audit(document_id,action,at,detail) VALUES (?,?,?,?)',
                 (doc_id, action, now(), detail))


def metadata(data):
    try:
        year = int(data.get('year', 0))
    except (ValueError, TypeError):
        raise Problem('ระบุปีการศึกษาเป็นตัวเลข เช่น 2570')
    if not 2500 <= year <= 2700:
        raise Problem('ปีการศึกษาต้องอยู่ระหว่าง 2500–2700')
    category = str(data.get('category', 'ทั่วไป'))
    if category not in ['ทั่วไป', 'ห้องเรียนปกติ', 'ห้องเรียนพิเศษ']:
        raise Problem('ประเภทเอกสารไม่ถูกต้อง')
    return year, category


def extract(name, raw):
    extension = Path(name).suffix.lower()
    units, faqs, warnings = [], [], []
    if extension == '.csv':
        text = None
        for encoding in ['utf-8-sig', 'cp874']:
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                pass
        if text is None or '\x00' in text:
            raise Problem('อ่าน CSV ไม่ได้ กรุณาบันทึกไฟล์แบบ CSV UTF-8')
        rows = list(csv.reader(io.StringIO(text)))
        if len(rows) < 2 or len(rows) > 1001:
            raise Problem('CSV ต้องมีหัวตารางและข้อมูล 1–1,000 รายการ')
        headers = [x.strip() for x in rows[0]]
        q_header = next((x for x in ['ตัวอย่างคำถาม', 'คำถาม', 'question'] if x in headers), None)
        a_header = next((x for x in ['คำตอบอัตโนมัติ', 'คำตอบ', 'answer'] if x in headers), None)
        if not q_header or not a_header:
            raise Problem('CSV ต้องมีคอลัมน์ คำถาม และ คำตอบ (หรือ ตัวอย่างคำถาม / คำตอบอัตโนมัติ)')
        for row_no, row in enumerate(rows[1:], 2):
            if not any(x.strip() for x in row):
                continue
            if len(row) != len(headers):
                raise Problem(f'รายการแถว {row_no} มีจำนวนคอลัมน์ไม่ตรงกับหัวตาราง')
            question, answer = row[headers.index(q_header)].strip(), row[headers.index(a_header)].strip()
            if not question or not answer:
                raise Problem(f'รายการแถว {row_no} ขาดคำถามหรือคำตอบ')
            locator = f'แถว {row_no}'
            units.append({'locator': locator, 'original': json.dumps(dict(zip(headers, row)), ensure_ascii=False),
                          'text': question + '\n' + answer, 'image': False})
            faqs.append({'id': uuid.uuid4().hex, 'question': question, 'answer': answer,
                         'locator': locator, 'enabled': True})
    elif extension == '.pdf':
        if not raw.startswith(b'%PDF-'):
            raise Problem('เนื้อหาไฟล์ไม่ใช่ PDF')
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted:
                raise Problem('PDF มีรหัสผ่าน กรุณาใช้สำเนาที่เปิดอ่านได้โดยไม่มีรหัสผ่าน')
            if len(reader.pages) > 60:
                raise Problem('รุ่นทดลองรองรับ PDF ไม่เกิน 60 หน้า')
            for page_no, page in enumerate(reader.pages, 1):
                text = page.extract_text() or ''
                resources = page.get('/Resources')
                resources = resources.get_object() if resources else {}
                xobjects = resources.get('/XObject')
                xobjects = xobjects.get_object() if xobjects else {}
                images = any(obj.get_object().get('/Subtype') == '/Image' for obj in xobjects.values())
                locator = f'หน้า {page_no}'
                units.append({'locator': locator, 'original': text, 'text': text, 'image': images or not text.strip()})
                if images or not text.strip():
                    warnings.append(f'{locator}: มีภาพหรืออ่านข้อความไม่ครบ หากข้อความใน PDF เป็นภาพ AI จะอ่านส่วนที่เป็นภาพไม่ได้')
        except Problem:
            raise
        except Exception:
            raise Problem('อ่าน PDF ไม่สำเร็จ กรุณาตรวจว่าไฟล์ไม่เสียหาย')
    else:
        raise Problem('รองรับเฉพาะไฟล์ .pdf และ .csv')
    if not units:
        raise Problem('ไม่พบข้อมูลในไฟล์')
    if sum(len(u['text']) for u in units) > 1_000_000:
        raise Problem('ข้อความมากเกินขนาดรุ่นทดลอง กรุณาแบ่งเอกสาร')
    return {'units': units, 'faqs': faqs, 'warnings': warnings}


def upload(data):
    year, category = metadata(data)
    name = str(data.get('name', '')).replace('\\', '/').split('/')[-1][:200]
    if not name:
        raise Problem('ไม่พบชื่อไฟล์')
    try:
        raw = base64.b64decode(data.get('file', ''), validate=True)
    except Exception:
        raise Problem('ข้อมูลไฟล์ไม่ถูกต้อง')
    if not raw or len(raw) > MAX_FILE:
        raise Problem('ไฟล์ต้องมีขนาดไม่เกิน 10 MB และไม่เป็นไฟล์ว่าง')
    sha = hashlib.sha256(raw).hexdigest()
    with db() as conn:
        duplicate = conn.execute('SELECT id FROM documents WHERE sha=? AND year=?', (sha, year)).fetchone()
        if duplicate:
            raise Problem('ไฟล์นี้มีอยู่ในปีการศึกษานี้แล้ว กรุณาเปิดรายการเดิม', 409)
    payload = extract(name, raw)
    doc_id = uuid.uuid4().hex
    original = DATA / 'originals' / (doc_id + Path(name).suffix.lower())
    original.write_bytes(raw)
    with db() as conn:
        conn.execute('INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                     (doc_id, name, sha, year, category, 'approved', 1, json.dumps(payload, ensure_ascii=False), now(), now(), now(), 'พร้อมใช้งานทันที'))
        audit(conn, doc_id, 'upload', 'เพิ่มเอกสารและเปิดใช้งานทันที')
    return detail(doc_id)


def detail(doc_id):
    with db() as conn:
        row = conn.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
    if not row:
        raise Problem('ไม่พบเอกสาร', 404)
    result = dict(row)
    result.update(json.loads(result.pop('payload')))
    return result


def document_list():
    with db() as conn:
        rows = conn.execute('SELECT * FROM documents ORDER BY updated_at DESC').fetchall()
    results = []
    for row in rows:
        item = dict(row)
        payload = json.loads(item.pop('payload'))
        item['count'] = sum(bool(f['enabled']) for f in payload['faqs'])
        item['pages'] = len(payload['units'])
        results.append(item)
    return results


def edit(doc_id, data):
    current = detail(doc_id)
    if data.get('revision') != current['revision']:
        raise Problem('เอกสารถูกแก้ไขแล้ว กรุณาเปิดรายการอีกครั้ง', 409)
    year, category = metadata(data)
    units = data.get('units', [])
    if not isinstance(units, list) or len(units) != len(current['units']):
        raise Problem('จำนวนหน้า/แถวไม่ตรงต้นฉบับ')
    for unit, old in zip(units, current['units']):
        if unit.get('locator') != old['locator'] or not isinstance(unit.get('text'), str):
            raise Problem('ตำแหน่งอ้างอิงไม่ตรงต้นฉบับ')
        if len(unit['text']) > 100_000:
            raise Problem('ข้อความในหน้าหรือแถวยาวเกินไป')
        unit['original'], unit['image'] = old['original'], old['image']
    faqs = data.get('faqs', [])
    if not isinstance(faqs, list) or len(faqs) > 1000:
        raise Problem('รองรับคำถามไม่เกิน 1,000 รายการต่อเอกสาร')
    locators = {u['locator'] for u in units}
    seen = set()
    for faq in faqs:
        if faq.get('locator') not in locators:
            raise Problem('กรุณาเลือกหน้า/แถวอ้างอิงให้ทุกคำถาม')
        for key, limit in [('question', 500), ('answer', 10000)]:
            if not isinstance(faq.get(key), str) or not faq[key].strip() or len(faq[key]) > limit:
                raise Problem('ทุกคำถามต้องมีคำถามและคำตอบครบ (คำถามไม่เกิน 500 และคำตอบไม่เกิน 10,000 ตัวอักษร)')
            faq[key] = faq[key].strip()
        faq['enabled'] = bool(faq.get('enabled'))
        faq['id'] = str(faq.get('id') or uuid.uuid4().hex)
        if faq['id'] in seen:
            raise Problem('รหัสคำถามซ้ำ')
        seen.add(faq['id'])
    payload = {'units': units, 'faqs': faqs, 'warnings': current['warnings']}
    next_status = 'inactive' if current['status'] == 'inactive' else 'approved'
    with db() as conn:
        conn.execute("UPDATE documents SET year=?,category=?,status=?,revision=revision+1,payload=?,updated_at=?,approved_at=? WHERE id=?",
                     (year, category, next_status, json.dumps(payload, ensure_ascii=False), now(), now(), doc_id))
        audit(conn, doc_id, 'edit', 'บันทึกการแก้ไขและพร้อมใช้งานทันที')
    return detail(doc_id)


def approve(doc_id, data):
    current = detail(doc_id)
    if data.get('revision') != current['revision']:
        raise Problem('ข้อมูลเปลี่ยนแล้ว กรุณาตรวจฉบับล่าสุด', 409)
    note = str(data.get('note', '')).strip() or 'เปิดใช้งานเอกสาร'
    with db() as conn:
        conn.execute("UPDATE documents SET status='approved',revision=revision+1,approved_at=?,updated_at=?,approval_note=? WHERE id=?",
                     (now(), now(), note, doc_id))
        audit(conn, doc_id, 'approve', note)
    return detail(doc_id)


def disable(doc_id, data):
    current = detail(doc_id)
    if data.get('revision') != current['revision']:
        raise Problem('ข้อมูลเปลี่ยนแล้ว กรุณาเปิดรายการอีกครั้ง', 409)
    with db() as conn:
        conn.execute("UPDATE documents SET status='inactive',revision=revision+1,updated_at=? WHERE id=?", (now(), doc_id))
        audit(conn, doc_id, 'disable')
    return detail(doc_id)


def normalize(text):
    text = unicodedata.normalize('NFC', text).lower()
    for old, new in [('ห้องธรรมดา', 'ห้องเรียนปกติ'), ('ห้องปกติ', 'ห้องเรียนปกติ'), ('ห้องพิเศษ', 'ห้องเรียนพิเศษ'), ('เมื่อไหร่', 'วันไหน'), ('เมื่อไร', 'วันไหน')]:
        text = text.replace(old, new)
    text = re.sub(r'(ครับ|ค่ะ|คะ|นะครับ|นะคะ)$', '', text.strip())
    return re.sub(r'[\s?？.!！,]+', '', text)


def missing_message(extra=''):
    base = f"{NO_DATA}{extra}" if extra else NO_DATA
    return f"{base} {SCHOOL_CONTACT}".strip()


def call_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        return ''
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1}
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        return "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return ''


def answer_from_context(question: str, context_blocks: list[str]) -> str:
    if not GEMINI_API_KEY or not context_blocks:
        return ''
    joined = "\n\n---\n\n".join(context_blocks)[:40000]
    prompt = (
        "คุณเป็นผู้ช่วยตอบคำถามของโรงเรียนชลกันยานุกูล\n"
        "กติกาเคร่งครัด:\n"
        "1. ตอบคำถามโดยอิงเฉพาะข้อมูลใน 'เอกสารของโรงเรียน' ด้านล่างนี้เท่านั้น\n"
        "2. ห้ามแต่งเติมข้อมูล ห้ามคาดเดา และห้ามนำความรู้ทั่วไปภายนอกมาตอบ\n"
        "3. เรียบเรียงคำตอบให้อ่านง่าย สุภาพ กระชับ และชัดเจน\n"
        "4. หากข้อมูลในเอกสารไม่เพียงพอหรือไม่เกี่ยวข้องกับคำถาม ให้ตอบว่า NOT_FOUND เท่านั้น ห้ามอธิบายเพิ่ม\n\n"
        f"เอกสารของโรงเรียน:\n{joined}\n\n"
        f"คำถาม: {question}"
    )
    reply = call_gemini(prompt)
    if not reply or 'NOT_FOUND' in reply:
        return ''
    return reply


def search(data):
    question = str(data.get('question', '')).strip()
    if not question or len(question) > 500:
        raise Problem('พิมพ์คำถาม 1–500 ตัวอักษร')
    year, _ = metadata({'year': data.get('year', 2570)})

    candidates = []
    context_blocks = []
    for item in document_list():
        if item['status'] != 'inactive' and item['year'] == year:
            doc = detail(item['id'])
            for faq in doc['faqs']:
                if faq['enabled']:
                    candidates.append((faq, doc))
                    context_blocks.append(f"[{doc['name']} - {faq['locator']}]\nถาม: {faq['question']}\nตอบ: {faq['answer']}")
            for unit in doc['units']:
                raw_text = (unit.get('text') or '').strip()
                if raw_text:
                    context_blocks.append(f"[{doc['name']} - {unit['locator']}]\n{raw_text}")

    if not context_blocks:
        return {'status': 'missing', 'answer': missing_message(), 'suggestions': []}

    key = normalize(question)
    exact = [(f, d) for f, d in candidates if normalize(f['question']) == key]
    if exact:
        answers = {f['answer'].strip() for f, d in exact}
        if len(answers) > 1:
            return {'status': 'conflict', 'answer': f'พบข้อมูลขัดแย้งกันในเอกสาร {SCHOOL_CONTACT}', 'suggestions': []}
        faq, doc = exact[0]
        polished = answer_from_context(question, [f"ถาม: {faq['question']}\nตอบ: {faq['answer']}"])
        return {'status': 'answer', 'answer': polished or faq['answer'], 'suggestions': []}

    ai_answer = answer_from_context(question, context_blocks)
    if ai_answer:
        return {'status': 'answer', 'answer': ai_answer, 'suggestions': []}

    ranked = []
    for faq, doc in candidates:
        candidate = normalize(faq['question'])
        score = SequenceMatcher(None, key, candidate, autojunk=False).ratio()
        if len(key) >= 4 and (key in candidate or candidate in key):
            score = max(score, .8)
        if score >= .38:
            ranked.append((score, faq['question']))
    suggestions = list(dict.fromkeys(q for _, q in sorted(ranked, reverse=True)))[:5]
    return {
        'status': 'choose' if suggestions else 'missing',
        'answer': 'พบคำถามใกล้เคียง กรุณาเลือกเรื่องที่ตรงกับคำถามของคุณค่ะ' if suggestions else missing_message(),
        'suggestions': suggestions
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, data, status=200):
        payload = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(payload)

    def guard(self, admin=False):
        if self.headers.get('Host') not in [f'127.0.0.1:{PORT}', f'localhost:{PORT}', '127.0.0.1:5173', 'localhost:5173']:
            raise Problem('อนุญาตเฉพาะการใช้งานบนเครื่องนี้', 403)
        origin = self.headers.get('Origin')
        if origin and origin not in [f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}', 'http://127.0.0.1:5173', 'http://localhost:5173']:
            raise Problem('ไม่อนุญาตคำขอจากเว็บไซต์อื่น', 403)
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            raise Problem('ไม่อนุญาตคำขอจากเว็บไซต์อื่น', 403)
        if admin and not secrets.compare_digest(self.headers.get('X-Admin-Token', ''), ADMIN_TOKEN):
            raise Problem('เซสชันผู้ดูแลหมดอายุ กรุณารีเฟรชหน้า', 401)

    def do_GET(self):
        try:
            self.guard()
            path = urlsplit(self.path).path
            if path == '/api/health':
                return self.send_json({'mode': 'local-only', 'ok': True})
            if path == '/api/admin/session':
                return self.send_json({'token': ADMIN_TOKEN, 'mode': 'local-only', 'owner': 'ครูเอกฤทธิ์ ลิขิตธนานันท์'})
            if path.startswith('/api/admin/'):
                self.guard(admin=True)
                if path == '/api/admin/documents':
                    return self.send_json(document_list())
                original_match = re.fullmatch(r'/api/admin/documents/([a-f0-9]{32})/original', path)
                if original_match:
                    document = detail(original_match[1])
                    extension = Path(document['name']).suffix.lower()
                    raw = (DATA / 'originals' / (document['id'] + extension)).read_bytes()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/pdf' if extension == '.pdf' else 'text/csv; charset=utf-8')
                    self.send_header('Content-Disposition', 'attachment')
                    self.send_header('Content-Length', str(len(raw)))
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('X-Content-Type-Options', 'nosniff')
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                match = re.fullmatch(r'/api/admin/documents/([a-f0-9]{32})', path)
                if match:
                    return self.send_json(detail(match[1]))
            if path.startswith('/api/'):
                raise Problem('ไม่พบรายการ', 404)
            relative = 'index.html' if path in ['/', '/admin'] else path.lstrip('/')
            file = (ROOT / 'dist' / relative).resolve()
            if not file.is_relative_to((ROOT / 'dist').resolve()) or not file.is_file():
                raise Problem('ไม่พบหน้าเว็บ กรุณา build ก่อน', 404)
            import mimetypes
            payload = file.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(payload)
        except Problem as error:
            self.send_json({'error': error.message}, error.status)

    def do_POST(self):
        try:
            path = urlsplit(self.path).path
            self.guard(admin=path.startswith('/api/admin/'))
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise Problem('ต้องส่งข้อมูลแบบ JSON', 415)
            try:
                size = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                raise Problem('ขนาดคำขอไม่ถูกต้อง')
            limit = 15 * 1024 * 1024 if path.startswith('/api/admin/') else 5000
            if not 0 < size <= limit:
                raise Problem('ข้อมูลคำขอใหญ่เกินไป', 413)
            self.connection.settimeout(30)
            try:
                data = json.loads(self.rfile.read(size))
            except (ValueError, UnicodeError):
                raise Problem('ข้อมูล JSON ไม่ถูกต้อง')
            if not isinstance(data, dict):
                raise Problem('ข้อมูลคำขอไม่ถูกต้อง')
            with LOCK:
                if path == '/api/chat':
                    return self.send_json(search(data))
                if path == '/api/admin/documents':
                    return self.send_json(upload(data), 201)
                match = re.fullmatch(r'/api/admin/documents/([a-f0-9]{32})/(save|approve|disable)', path)
                if match:
                    actions = {'save': edit, 'approve': approve, 'disable': disable}
                    return self.send_json(actions[match[2]](match[1], data))
            raise Problem('ไม่พบรายการ', 404)
        except Problem as error:
            self.send_json({'error': error.message}, error.status)
        except Exception:
            self.send_json({'error': 'ดำเนินการไม่สำเร็จ ไฟล์หรือข้อมูลอาจไม่ถูกต้อง กรุณาลองอีกครั้ง'}, 500)


if __name__ == '__main__':
    initialize()
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print(f'Local preview: http://127.0.0.1:{PORT}/admin', flush=True)
    print('Single-teacher local mode. Do not expose this server to the Internet.', flush=True)
    server.serve_forever()