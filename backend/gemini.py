import json
import re
import socket
import urllib.request
import urllib.error
import config
from config import Problem

def generate(parts, instruction):
    if not config.API_KEY:
        raise Problem('กรุณาใส่ GEMINI_API_KEY ในไฟล์ .env แล้วเปิดระบบใหม่', 503)
    if not re.fullmatch(r'[a-zA-Z0-9.\-]+', config.MODEL):
        raise Problem('ชื่อ GEMINI_MODEL ไม่ถูกต้อง', 503)
    body = {'systemInstruction': {'parts': [{'text': instruction}]},
            'contents': [{'role': 'user', 'parts': parts}],
            'generationConfig': {'temperature': 0, 'responseMimeType': 'application/json'}}
    request = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{config.MODEL}:generateContent',
        data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'x-goog-api-key': config.API_KEY})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            data = json.load(response)
        candidate = data.get('candidates', [{}])[0]
        if candidate.get('finishReason') != 'STOP':
            raise Problem('AI อ่านข้อมูลไม่สำเร็จหรือคำตอบไม่ครบ กรุณาลองใหม่', 502)
        result = json.loads(''.join(p.get('text', '') for p in candidate['content']['parts'] if not p.get('thought')))
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except urllib.error.HTTPError as error:
        messages = {429: 'โควตา AI เต็มชั่วคราว กรุณารอแล้วลองใหม่',
                    401: 'API key ไม่ถูกต้อง', 403: 'API key ไม่มีสิทธิ์ใช้งาน',
                    404: 'ไม่พบโมเดล กรุณาตรวจ GEMINI_MODEL ใน .env',
                    400: 'AI ไม่รับคำขอนี้ กรุณาตรวจ API key โมเดล และขนาดเอกสาร'}
        raise Problem(messages.get(error.code, 'บริการ AI ขัดข้อง กรุณาลองใหม่'), 429 if error.code == 429 else 502) from None
    except (TimeoutError, socket.timeout, urllib.error.URLError):
        raise Problem('เชื่อมต่อ AI ไม่สำเร็จหรือหมดเวลา กรุณาลองใหม่', 504) from None
    except (KeyError, IndexError, ValueError):
        raise Problem('AI ส่งข้อมูลรูปแบบไม่ถูกต้อง กรุณาลองใหม่', 502) from None
