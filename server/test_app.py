import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from pypdf import PdfWriter
import app


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        app.DATA = Path(self.temp.name)
        app.initialize()

    def tearDown(self):
        self.temp.cleanup()

    def upload_csv(self, answer='28 มีนาคม 2570', year=2570, question='สอบห้องเรียนปกติวันไหน'):
        content=f'คำถาม,คำตอบ\n{question},{answer}\n'.encode('utf-8-sig')
        return app.upload({'name':'test.csv','year':year,'category':'ห้องเรียนปกติ','file':base64.b64encode(content).decode()})

    def approve(self,doc):
        return app.approve(doc['id'],{'revision':doc['revision'],'reviewed':True,'note':'ตรวจแล้ว'})

    def test_draft_approval_edit_and_disable(self):
        doc=self.upload_csv()
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหน'})['status'],'missing')
        doc=self.approve(doc)
        self.assertEqual(app.search({'question':'สอบห้องธรรมดาเมื่อไหร่'})['answer'],'28 มีนาคม 2570')
        doc['faqs'][0]['answer']='29 มีนาคม 2570'
        doc=app.edit(doc['id'],doc)
        self.assertEqual(doc['status'],'draft')
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหน'})['status'],'missing')
        doc=self.approve(doc)
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหน'})['answer'],'29 มีนาคม 2570')
        app.disable(doc['id'],{'revision':doc['revision']})
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหน'})['status'],'missing')

    def test_year_unknown_and_ambiguous(self):
        self.approve(self.upload_csv())
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหน','year':2569})['status'],'missing')
        self.assertEqual(app.search({'question':'สอบห้องเรียนปกติวันไหนปี 2569'})['status'],'missing')
        self.assertEqual(app.search({'question':'สมัครวันไหน'})['status'],'choose')
        self.assertEqual(app.search({'question':'อาหารมังสวิรัติ'})['answer'],app.NO_DATA)

    def test_conflicts_blocked_and_version_checked(self):
        first=self.upload_csv()
        self.approve(first)
        second=self.upload_csv('30 มีนาคม 2570')
        with self.assertRaises(app.Problem) as caught:
            self.approve(second)
        self.assertEqual(caught.exception.status,409)
        with self.assertRaises(app.Problem):
            app.edit(first['id'],first)

    def test_duplicate_bad_csv_and_confirmation(self):
        doc=self.upload_csv()
        with self.assertRaises(app.Problem):
            self.upload_csv()
        with self.assertRaises(app.Problem):
            app.extract('bad.csv','คำถาม,คำตอบ\nไม่ครบ\n'.encode())
        with self.assertRaises(app.Problem):
            app.approve(doc['id'],{'revision':1,'reviewed':False,'note':'ทดสอบ'})

    def test_scan_pdf_needs_curated_answer(self):
        writer=PdfWriter();writer.add_blank_page(width=200,height=200)
        buffer=io.BytesIO();writer.write(buffer)
        doc=app.upload({'name':'scan.pdf','year':2570,'file':base64.b64encode(buffer.getvalue()).decode()})
        self.assertTrue(doc['units'][0]['image'])
        self.assertTrue(doc['warnings'])
        self.assertEqual(doc['faqs'],[])
        with self.assertRaises(app.Problem):
            self.approve(doc)
        doc['units'][0]['text']='สมัครวันที่ 17–21 มีนาคม 2570'
        doc['faqs']=[{'id':'faq1','question':'สมัครวันไหน','answer':'17–21 มีนาคม 2570','locator':'หน้า 1','enabled':True}]
        doc=app.edit(doc['id'],doc)
        self.assertEqual(doc['units'][0]['original'],'')
        self.approve(doc)
        self.assertEqual(app.search({'question':'สมัครวันไหน'})['answer'],'17–21 มีนาคม 2570')

    def test_local_http_guard_and_original_is_private(self):
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        app.PORT=server.server_address[1]
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{app.PORT}'
        try:
            with urllib.request.urlopen(base+'/api/admin/session') as response:
                self.assertEqual(json.load(response)['mode'],'local-only')
            for url,headers,expected in [('/api/admin/documents',{},401),('/api/admin/session',{'Origin':'https://evil.example'},403),('/api/health',{'Host':'evil.example'},403),('/server/data/knowledge.sqlite3',{},404)]:
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(urllib.request.Request(base+url,headers=headers))
                self.assertEqual(caught.exception.code,expected)
            req=urllib.request.Request(base+'/api/admin/documents',headers={'X-Admin-Token':app.ADMIN_TOKEN})
            with urllib.request.urlopen(req) as response:
                self.assertEqual(json.load(response),[])
        finally:
            server.shutdown();server.server_close();thread.join()


if __name__=='__main__':
    unittest.main()
