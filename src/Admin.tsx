import { useEffect, useState } from 'react'

export default function Admin() {
  const [token, setToken] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('กำลังตรวจการเชื่อมต่อ…')
  useEffect(() => {
    fetch('/api/admin/session').then(async response => {
      const data = await response.json()
      if (!response.ok) throw new Error(data.error)
      setToken(data.token)
      setMessage(data.configured ? `พร้อมใช้งาน มีเอกสาร ${data.count} ไฟล์` : 'ใส่ GEMINI_API_KEY ในไฟล์ .env แล้วเปิดระบบใหม่ก่อนอัปโหลด')
    }).catch(() => setMessage('เชื่อมต่อหลังบ้านไม่ได้ กรุณาเปิด start-local.cmd'))
  }, [])
  async function upload() {
    if (!file || busy) return
    if (file.size > 5 * 1024 * 1024) { setMessage('ไฟล์ต้องไม่เกิน 5 MB'); return }
    setBusy(true); setMessage('กำลังให้ AI อ่านและบันทึกไฟล์ กรุณารอสักครู่…')
    try {
      const encoded = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result).split(',')[1])
        reader.onerror = () => reject(new Error('อ่านไฟล์ไม่ได้'))
        reader.readAsDataURL(file)
      })
      const response = await fetch('/api/upload', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token }, body: JSON.stringify({ name: file.name, file: encoded }), signal: AbortSignal.timeout(120000) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error)
      setMessage(data.message)
    } catch (error) { setMessage(error instanceof TypeError ? 'การเชื่อมต่อกับหลังบ้านขาดหาย กรุณารีเฟรชหน้านี้แล้วลองใหม่ หากยังไม่ได้ให้เปิด start-local.cmd' : error instanceof DOMException && error.name === 'TimeoutError' ? 'รอคำตอบเกินเวลา กรุณารีเฟรชแล้วลองอัปโหลดไฟล์เดิมอีกครั้ง' : error instanceof Error ? error.message : 'อัปโหลดไม่สำเร็จ') }
    finally { setBusy(false) }
  }
  return <main style={{ maxWidth: 640, margin: '60px auto', padding: 24, fontFamily: 'sans-serif', lineHeight: 1.8 }}>
    <h1 style={{ fontSize: 28, fontWeight: 700 }}>อัปโหลดข้อมูลให้ AI</h1>
    <p>PDF หรือ CSV ขนาดไม่เกิน 5 MB ต่อไฟล์</p>
    <form onSubmit={event => { event.preventDefault(); void upload() }}>
      <label htmlFor="document">ไฟล์ข้อมูล</label><br />
      <input id="document" type="file" accept=".pdf,.csv" required disabled={busy} onChange={event => setFile(event.target.files?.[0] || null)} />
      <button disabled={busy || !file || !token} style={{ display: 'block', marginTop: 20, padding: '10px 24px', border: '1px solid #aaa', borderRadius: 8, cursor: 'pointer', opacity: busy || !file ? 0.5 : 1 }}>{busy ? 'กำลังประมวลผล…' : 'อัปโหลด'}</button>
    </form>
    <p role="status" aria-live="polite" style={{ marginTop: 20 }}>{message}</p>
    <p style={{ fontSize: 14 }}>อัปโหลดชื่อเดิมเพื่อแทนไฟล์เดิม · ชื่อใหม่จะเพิ่มเอกสาร<br />ไฟล์จะถูกส่งให้ Google Gemini ประมวลผล และเก็บต้นฉบับบนเครื่องนี้</p>
    <a href="/" style={{ textDecoration: 'underline' }}>ไปหน้าถามคำถาม</a>
    <p style={{ fontSize: 12, marginTop: 24 }}>สำหรับครูทดลองบนเครื่องนี้เท่านั้น ยังไม่มีระบบเข้าสู่ระบบสำหรับเปิดสาธารณะ</p>
  </main>
}
