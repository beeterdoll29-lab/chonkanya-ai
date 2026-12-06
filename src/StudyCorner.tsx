import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

const subjects: Record<string, string[]> = {
 'คณิตศาสตร์': ['สมการกำลังสอง', 'ความคล้าย', 'ความน่าจะเป็น'],
 'วิทยาศาสตร์': ['วงจรไฟฟ้า', 'พันธุกรรม', 'ปฏิกิริยาเคมี'],
 'ภาษาอังกฤษ': ['Tenses', 'Reading comprehension', 'คำศัพท์พื้นฐาน'],
 'ภาษาไทย': ['การอ่านจับใจความ', 'ชนิดของคำ', 'คำเป็นคำตาย'],
 'สังคมศึกษา': ['หน้าที่พลเมือง', 'เศรษฐศาสตร์เบื้องต้น', 'ภูมิศาสตร์'],
}
export default function StudyCorner() {
 const [subject,setSubject]=useState('คณิตศาสตร์')
 const [topic,setTopic]=useState('')
 const [query,setQuery]=useState('')
 function prepare(value:string){if(value.trim())setQuery(`ติวสอบเข้า ม.4 ${subject} ${value.trim()} อธิบาย พร้อมเฉลย`)}
 return <section className="study-corner" id="study" aria-labelledby="study-title">
  <div className="study-heading"><span aria-hidden="true">📚</span><div><p>วันละนิด เก่งขึ้นอีกหน่อย ♡</p><h2 id="study-title">มุมทบทวนก่อนสอบ</h2></div></div>
  <p className="study-description">เลือกวิชา พิมพ์เรื่องที่ยังไม่เข้าใจ แล้วไปหาคลิปเรียนด้วยกัน</p>
  <div className="study-subjects" role="group" aria-label="เลือกวิชาที่ต้องการทบทวน">{Object.keys(subjects).map(name=><Button type="button" key={name} variant={name===subject?'default':'outline'} aria-pressed={name===subject} onClick={()=>{setSubject(name);setTopic('');setQuery('')}}>{name}</Button>)}</div>
  <form className="study-search" onSubmit={event=>{event.preventDefault();prepare(topic)}}><label htmlFor="study-topic">อยากทบทวนเรื่องอะไร?</label><div><Input id="study-topic" value={topic} onChange={event=>{setTopic(event.target.value);setQuery('')}} placeholder={`เช่น ${subjects[subject][0]}`} maxLength={160} required pattern=".*\S.*"/><Button type="submit">ค้นหาคลิป ♡</Button></div></form>
  <div className="study-topics"><span>ลองเริ่มจาก</span>{subjects[subject].map(name=><button type="button" key={name} onClick={()=>{setTopic(name);prepare(name)}}>{name}</button>)}</div>
  <p className="study-note">หัวข้อข้างต้นเป็นตัวอย่างสำหรับทบทวน ไม่ใช่ขอบเขตข้อสอบที่โรงเรียนประกาศ</p>
  {query && <div className="study-results" role="status"><h3>พร้อมค้นหาเรื่อง “{topic.trim()}”</h3><p>เลือกแพลตฟอร์มเพื่อเปิดผลค้นหาในแท็บใหม่</p><div className="study-platforms"><a href={`https://www.youtube.com/results?search_query=${encodeURIComponent(query)}`} target="_blank" rel="noopener noreferrer">▶ ค้นหาบน YouTube</a><a href={`https://www.tiktok.com/search?q=${encodeURIComponent(query)}`} target="_blank" rel="noopener noreferrer">♪ ค้นหาบน TikTok</a></div><p className="study-note">ยังไม่ได้คัดกรองคลิปโดยครู • TikTok อาจขอให้เข้าสู่ระบบ • ขณะนี้ยังไม่แสดงวิดีโอภายในเว็บนี้</p></div>}
  <div className="study-routine"><h3>ดูแล้วลองทำ จะรู้ว่าเข้าใจแค่ไหน ✦</h3><div><p><strong>1. เลือกหนึ่งเรื่อง</strong><span>เริ่มจากจุดที่ยังไม่เข้าใจ</span></p><p><strong>2. ดูและจดสรุป</strong><span>เขียนใจความด้วยคำของตัวเอง</span></p><p><strong>3. ลองทำโจทย์</strong><span>ปิดคลิปก่อน แล้วเช็กวิธีทำ</span></p></div></div>
 </section>
}
