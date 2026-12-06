import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch
from pypdf import PdfWriter
import config
import gemini
import knowledge
import main

def encoded(text):
    return base64.b64encode(text.encode()).decode()

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.location = patch.object(config, 'DATA', Path(self.temp.name))
        self.location.start()
        self.ai = patch.object(gemini, 'generate', return_value={'readable': True, 'summary': 'ข้อมูลการสมัคร'})
        self.mock = self.ai.start()

    def tearDown(self):
        self.ai.stop()
        self.location.stop()
        self.temp.cleanup()

    def upload(self, text='question,answer\nวันสอบ,28 มีนาคม 2570'):
        return knowledge.upload('test.csv', encoded(text))

    def test_duplicate_and_replacement_failure_preserves_original(self):
        self.upload()
        self.upload()
        self.assertEqual(self.mock.call_count, 1)
        original = knowledge.documents()[0]['original']
        self.mock.side_effect = config.Problem('quota', 429)
        with self.assertRaises(config.Problem):
            self.upload('question,answer\nวันสอบ,ใหม่')
        self.assertEqual(knowledge.documents()[0]['original'], original)
        self.mock.side_effect = None
        self.upload('question,answer\nวันสอบ,ใหม่')
        self.assertEqual(len(knowledge.documents()), 1)
        self.assertNotEqual(knowledge.documents()[0]['original'], original)

    def test_invalid_input_never_calls_ai(self):
        for name, data in [('bad.exe', encoded('abc')), ('../a.csv', encoded('a,b\nx,y')), ('a.csv', '!!!'), ('a.csv', encoded('a,b')), ('a.pdf', encoded('not pdf'))]:
            with self.subTest(name=name, data=data), self.assertRaises(config.Problem):
                knowledge.upload(name, data)
        self.mock.assert_not_called()

    def test_unreadable_and_capacity_leave_no_data(self):
        self.mock.return_value = {'readable': False}
        with self.assertRaises(config.Problem):
            self.upload()
        self.assertEqual(knowledge.documents(), [])
        with patch.object(config, 'MAX_TOTAL', 1), self.assertRaises(config.Problem):
            self.upload()

    def test_pdf_original_reaches_ai(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        stream = io.BytesIO()
        writer.write(stream)
        raw = stream.getvalue()
        knowledge.upload('scan.pdf', base64.b64encode(raw).decode())
        sent = self.mock.call_args.args[0][0]['inlineData']
        self.assertEqual(base64.b64decode(sent['data']), raw)

    def test_chat_uses_original_and_validates_evidence_ids(self):
        self.assertEqual(knowledge.chat('วันสอบ')['answer'], knowledge.UNKNOWN)
        self.upload()
        self.mock.return_value = {'found': True, 'answer': '28 มีนาคม 2570', 'document_ids': [1]}
        self.assertEqual(knowledge.chat('วันสอบ')['answer'], '28 มีนาคม 2570')
        self.assertIn('28 มีนาคม 2570', self.mock.call_args.args[0][1]['text'])
        for result in [{'found': False}, {'found': True, 'answer': 'invented', 'document_ids': [999]}, {'found': True, 'answer': 'invented', 'document_ids': []}]:
            self.mock.return_value = result
            self.assertEqual(knowledge.chat('ค่าเทอม')['answer'], knowledge.UNKNOWN)

    def test_http_security_and_chat(self):
        server = main.ThreadingHTTPServer(('127.0.0.1', 0), main.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        port = server.server_address[1]
        def request(path, data=None, headers=None):
            request = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=None if data is None else json.dumps(data).encode(), headers={'Content-Type': 'application/json', **(headers or {})})
            return urllib.request.urlopen(request)
        try:
            with patch.object(config, 'PORT', port):
                with request('/api/admin/session') as response:
                    token = json.load(response)['token']
                with self.assertRaises(urllib.error.HTTPError) as error:
                    request('/api/upload', {'name': 'x.csv', 'file': encoded('a,b\nc,d')})
                self.assertEqual(error.exception.code, 403)
                with request('/api/upload', {'name': 'x.csv', 'file': encoded('a,b\nc,d')}, {'X-Admin-Token': token}) as response:
                    self.assertEqual(response.status, 200)
                for path in ('/.env', '/backend/data/knowledge.sqlite3'):
                    with self.assertRaises(urllib.error.HTTPError):
                        request(path)
                with self.assertRaises(urllib.error.HTTPError):
                    request('/api/admin/session', headers={'Origin': 'https://evil.example'})
                self.mock.return_value = {'found': False}
                with request('/api/chat', {'question': 'ค่าเทอม'}) as response:
                    self.assertEqual(json.load(response)['answer'], knowledge.UNKNOWN)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()

class GeminiTests(unittest.TestCase):
    def test_missing_key_and_provider_errors(self):
        with patch.object(config, 'API_KEY', ''), self.assertRaises(config.Problem) as error:
            gemini.generate([], '')
        self.assertEqual(error.exception.status, 503)
        for cause, status in [(TimeoutError(), 504), (urllib.error.HTTPError('url', 429, 'quota', {}, None), 429)]:
            with patch.object(config, 'API_KEY', 'test'), patch('urllib.request.urlopen', side_effect=cause), self.assertRaises(config.Problem) as error:
                gemini.generate([], '')
            self.assertEqual(error.exception.status, status)

if __name__ == '__main__':
    unittest.main()
