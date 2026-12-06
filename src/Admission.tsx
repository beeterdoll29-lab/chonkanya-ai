import StudyCorner from './StudyCorner'
import ExamCountdown from './ExamCountdown'
import { useEffect, useRef, useState } from 'react'
import SchoolScene from './SchoolScene'
import './kawaii.css'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
const examples = ['สมัครห้องเรียนปกติวันไหน','สมัครห้องเรียนพิเศษ ม.4 วันไหน','ห้องเรียนปกติมีแผนการเรียนอะไรบ้าง','ค่าเทอม ม.4 เท่าไหร่']
const API_URL = 'https://chonkanya-ai.beeterdoll29.workers.dev/'
export default function Admission(){
 const [question,setQuestion]=useState('')
 const [messages,setMessages]=useState<{role:string;text:string;suggestions?:string[]}[]>([])
 const [busy,setBusy]=useState(false)
 const log=useRef<HTMLDivElement>(null)
 useEffect(()=>{if(log.current)log.current.scrollTop=log.current.scrollHeight},[messages])
 
async function ask(text: string) {
  if (!text.trim() || busy) return

  const conversation = [
    ...messages.map((m) => ({
      role: m.role === 'bot' ? 'assistant' : 'user',
      content: m.text
    })),
    {
      role: 'user',
      content: text.trim()
    }
  ].slice(-8)

  setMessages(old => [
    ...old,
    { role: 'user', text: text.trim() }
  ])

  setQuestion('')
  setBusy(true)

  try {
    const response = await fetch(API_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        messages: conversation
      })
    })

    const data = await response.json()

    if (!response.ok || !data.answer) {
      throw new Error(data.error || 'ไม่สามารถรับคำตอบจาก AI ได้')
    }

    setMessages(old => [
      ...old,
      {
        role: 'bot',
        text: data.answer,
        suggestions: data.suggestions || []
      }
    ])

  } catch (error) {
    console.error('CHONKANYA AI ERROR:', error)

    setMessages(old => [
      ...old,
      {
        role: 'bot',
        text: 'ขณะนี้เชื่อมต่อระบบไม่ได้ กรุณาลองใหม่อีกครั้งค่ะ'
      }
    ])

  } finally {
    setBusy(false)
  }
}

 return <div className="kawaii-page">
 <header className="school-nav"><a className="school-brand" href="#"><img src="/school-logo.jpg" alt="ตราประจำโรงเรียนชลกันยานุกูล"/><span><strong>CHONKANYA</strong><small>AI ADMISSION · ชลกันยานุกูล</small></span></a><ExamCountdown/></header>
 <nav className="study-nav" aria-label="ทางลัด"><a href="#question">💬 ถามเรื่องสมัคร</a><a href="#study">📚 ทบทวนก่อนสอบ</a></nav><main><section className="garden" id="chat"><div className="garden-inner"><div className="section-title"><span>YOUR NEXT CHAPTER</span><h1>เริ่มถามเรื่องเรียนต่อ <span aria-hidden="true">♡</span></h1><p>เลือกคำถามที่สนใจ หรือพิมพ์ไว้ในช่องแชตได้เลยค่ะ</p></div><div className="workspace"><aside className="side-notes"><div className="date-note"><img className="date-mascots" src="/date-mascots.gif" alt="" aria-hidden="true"/><span className="note-tag">SAVE THE DATE</span><h3>ปักหมุดวันสมัคร <span className="wiggle-flower" aria-hidden="true">✿</span></h3><p className="date-intro">เตรียมตัวให้พร้อม แล้วพบกันนะ ♡</p><div className="date-row"><span className="date-icon" aria-hidden="true">☆</span><div><p>ห้องเรียนพิเศษ</p><strong>18–22 ก.พ. 2570</strong></div></div><div className="date-row"><span className="date-icon peach" aria-hidden="true">♡</span><div><p>ห้องเรียนปกติ</p><strong>17–21 มี.ค. 2570</strong></div></div></div><div className="little-note"><span aria-hidden="true">☺</span><div><h3>เตรียมตัวทีละนิด ก็พร้อมได้</h3><p>เริ่มจากดูวันสมัคร แล้วค่อยเตรียม<br/>เอกสารไปด้วยกันนะ</p></div></div><p className="prototype-note">นี่คือหน้าตัวอย่างสำหรับทดลองใช้งาน<br/>เชื่อม AI ผ่านระบบหลังบ้าน</p></aside>
 <Card className="chat-card"><CardHeader className="chat-heading"><div className="chat-identity"><div className="bot-face" aria-hidden="true">•ᴗ•</div><div><CardTitle>เพื่อนช่วยเรื่องเรียนต่อ</CardTitle><p>CHONKANYA AI · ปี 2570</p></div></div><Button variant="ghost" className="reset-chat" disabled={busy} onClick={()=>setMessages([])}>เริ่มใหม่</Button></CardHeader><CardContent className="chat-body"><form className="chat-form" onSubmit={e=>{e.preventDefault();ask(question)}}><label htmlFor="question" className="sr-only">คำถามเรื่องสมัครเรียน</label><Input id="question" placeholder="วันนี้อยากรู้เรื่องอะไร พิมพ์ได้เลย…" value={question} onChange={e=>setQuestion(e.target.value)} maxLength={500} required/><Button type="submit" disabled={busy}>{busy?'กำลังค้น…':'ส่ง'} <span aria-hidden="true">♡</span></Button></form><div ref={log} role="log" aria-live="polite" aria-label="ข้อความสนทนา" className="chat-messages"><span className="conversation-label">เริ่มต้นบทสนทนาดี ๆ กัน ♡</span><div className="message bot-message"><strong>สวัสดีค่ะ ยินดีต้อนรับสู่ชลกันยา 🌷</strong><p>กำลังเตรียมตัวเข้า ม.4 อยู่ใช่ไหมคะ?<br/>เลือกคำถามด้านล่าง หรือพิมพ์เพื่อถามจากเอกสารที่ครูอัปโหลดค่ะ</p></div>{messages.map((m,i)=><div key={i} className={'message '+(m.role==='user'?'user-message':'bot-message')}>{m.text}{m.suggestions?.map(q=><button className="answer-suggestion" type="button" disabled={busy} key={q} onClick={()=>void ask(q)}>{q}</button>)}</div>)}</div><div className="quick-questions"><p>ลองถามเรื่องนี้ดูสิ</p><div>{examples.map((text,i)=><Button key={text} variant="outline" disabled={busy} onClick={()=>void ask(text)}><span aria-hidden="true">{['✦','♡','▤','฿'][i]}</span>{text}</Button>)}</div></div><p className="chat-disclaimer">AI ตอบจากเอกสารที่ครูอัปโหลด · คำถามส่งให้ Google Gemini</p></CardContent></Card></div></div></section><StudyCorner/><section className="welcome"><div className="scene"><span className="scene-note">สวัสดีเด็กชลหญิง ม.4 แล้ว<br/>ลูกนางกมุท ♡</span><SchoolScene/></div></section>
 </main><footer className="creator-footer"><div className="creator-credit"><img className="creator-puppy" src="/creator-puppy.gif" alt="ลูกหมาน่ารักใส่หูฟัง"/><div><p className="creator-label">สร้างสรรค์ด้วยความใส่ใจ <span aria-hidden="true">♡</span></p><p className="creator-name" aria-label="ครูเอกฤทธิ์ ลิขิตธนานันท์"><span aria-hidden="true">ครูเอกฤทธิ์</span>{' '}<span aria-hidden="true">ลิขิตธนานันท์</span></p><p className="creator-caption">ผู้สร้าง CHONKANYA AI ADMISSION <span aria-hidden="true">✿</span></p></div></div></footer></div>
}

