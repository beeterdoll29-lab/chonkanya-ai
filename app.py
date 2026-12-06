import os
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
from google import genai
from google.genai import types

app = Flask(__name__)

# ตั้งค่าโฟลเดอร์เก็บไฟล์และฐานข้อมูลจำลอง (JSON)
UPLOAD_FOLDER = 'uploads'
DATA_FILE = 'database.json'
ALLOWED_EXTENSIONS = {'pdf', 'csv'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # จำกัดขนาด 10 MB ตามภาพ

# ใส่ Gemini API Key ของคุณฟลุคตรงนี้ (หรือตั้งใน Environment Variable: GEMINI_API_KEY)
client = genai.Client(api_key="YOUR_GEMINI_API_KEY")

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_data():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def analyze_file_with_ai(filepath, academic_year, category):
    """ส่งไฟล์ให้ Gemini อ่านและวิเคราะห์ข้อมูล"""
    # อัปโหลดไฟล์เข้า Gemini File API (รองรับทั้ง PDF และ CSV)
    uploaded_file = client.files.upload(file=filepath)
    
    prompt = f"""
    คุณคือผู้ช่วยวิเคราะห์ข้อมูลอัจฉริยะ จงอ่านเอกสารที่แนบมานี้ (ปีการศึกษา {academic_year} หมวดหมู่: {category})
    แล้วสรุปข้อมูลสำคัญออกมาให้เข้าใจง่าย ชัดเจน เพื่อนำไปแสดงบนหน้าเว็บไซต์หลัก (Homepage)
    
    รูปแบบการตอบกลับ (ใช้ภาษาไทยที่สุภาพและกระชับ):
    1. หัวข้อสรุปสั้นๆ 1 บรรทัด
    2. ประเด็นสำคัญ / สถิติ หรือข้อมูลเด่นจากไฟล์ (จัดเป็นข้อๆ)
    3. ข้อเสนอแนะหรือจุดที่ควรทราบเพิ่มเติม (ถ้ามี)
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[uploaded_file, prompt]
    )
    
    # ลบไฟล์ออกจาก server ของ Google หลังวิเคราะห์เสร็จเพื่อความปลอดภัย
    client.files.delete(name=uploaded_file.name)
    
    return response.text

# --- หน้าบ้าน (Homepage) ---
@app.route('/')
def index():
    records = load_data()
    # เรียงจากใหม่ไปเก่า
    records.reverse()
    return render_template('index.html', records=records)

# --- หน้าหลังบ้าน (Admin - อัพโหลดไฟล์อย่างเดียว) ---
@app.route('/admin', methods=['GET', 'POST'])
def admin():
    message = None
    if request.method == 'POST':
        academic_year = request.form.get('academic_year', '2570')
        category = request.form.get('category', 'ทั่วไป')
        file = request.files.get('document')

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            try:
                # ส่งไฟล์ให้ AI วิเคราะห์
                ai_summary = analyze_file_with_ai(filepath, academic_year, category)

                # บันทึกผลลัพธ์ลง database.json เพื่อไปโชว์หน้าบ้าน
                records = load_data()
                records.append({
                    'id': len(records) + 1,
                    'academic_year': academic_year,
                    'category': category,
                    'filename': file.filename,
                    'ai_analysis': ai_summary,
                    'created_at': datetime.now().strftime('%d/%m/%Y %H:%M')
                })
                save_data(records)
                message = "อัปโหลดและให้ AI วิเคราะห์ข้อมูลขึ้นหน้าโฮมเพจเรียบร้อยแล้ว!"
            except Exception as e:
                message = f"เกิดข้อผิดพลาดในการวิเคราะห์ AI: {str(e)}"
        else:
            message = "กรุณาเลือกไฟล์ PDF หรือ CSV เท่านั้น (ขนาดไม่เกิน 10 MB)"

    return render_template('admin.html', message=message)

if __name__ == '__main__':
    # รันที่พอร์ต 8787 ตามรูปตัวอย่างเป๊ะๆ
    app.run(host='127.0.0.1', port=8787, debug=True)