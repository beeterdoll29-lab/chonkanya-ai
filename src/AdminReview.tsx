import { useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import './admin.css'

type Unit = { locator: string; original: string; text: string; image: boolean }
type Faq = { id: string; question: string; answer: string; locator: string; enabled: boolean }
type Document = { id: string; name: string; year: number; category: string; status: string; revision: number; count?: number; pages?: number; updated_at: string; approved_at: string | null; approval_note: string; units: Unit[]; faqs: Faq[]; warnings: string[] }
type ChatResult = { status: string; answer: string; suggestions: string[] }
const statuses: Record<string,string> = { draft: 'รอตรวจ', approved: 'ใช้งานอยู่', inactive: 'หยุดใช้งาน' }
const categories = ['ทั่วไป', 'ห้องเรียนปกติ', 'ห้องเรียนพิเศษ']

export default function Admin() {
 const token = useRef('')
 const [ready,setReady] = useState(false)
 const [docs,setDocs] = useState<Document[]>([])
 const [selected,setSelected] = useState<Document|null>(null)
 const [busy,setBusy] = useState(false)
 const [error,setError] = useState('')
 const [notice,setNotice] = useState('')
 const [year,setYear] = useState(2570)
 const [category,setCategory] = useState('ทั่วไป')
 const [file,setFile] = useState<File|null>(null)
 const fileInput=useRef<HTMLInputElement>(null)
 const [unitIndex,setUnitIndex] = useState(0)
 const [faqIndex,setFaqIndex] = useState(0)
 const [dirty,setDirty] = useState(false)
 const [reviewed,setReviewed] = useState(false)
 const [note,setNote] = useState('')
 const [testQuestion,setTestQuestion]=useState('')
 const [result,setResult]=useState<ChatResult|null>(null)

 async function api<T>(path:string,body?:unknown):Promise<T>{
  const response=await fetch('/api/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Admin-Token':token.current},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(120000)})
  let value
  try{value=await response.json()}catch{throw new Error('หลังบ้านยังไม่พร้อม กรุณาเปิด start-local.cmd แล้วลองอีกครั้ง')}
  if(!response.ok)throw new Error(value.error||'ดำเนินการไม่สำเร็จ')
  return value
 }
 async function refresh(){setDocs(await api<Document[]>('admin/documents'))}
 function choose(doc:Document){setSelected(doc);setUnitIndex(0);setFaqIndex(0);setDirty(false);setReviewed(false);setNote(doc.approval_note||'');setResult(null)}
 async function run(action:()=>Promise<void>){setBusy(true);setError('');setNotice('');try{await action()}catch(e){setError(e instanceof Error?e.message:'ไม่สามารถเชื่อมต่อหลังบ้านได้')}finally{setBusy(false)}}
 useEffect(()=>{let mounted=true;void (async()=>{try{const response=await fetch('/api/admin/session');if(!response.ok)throw Error();const data=await response.json();if(mounted){token.current=data.token;setReady(true);setDocs(await api<Document[]>('admin/documents'))}}catch{if(mounted)setError('หลังบ้านยังไม่ทำงาน กรุณาเปิด start-local.cmd แล้วรีเฟรชหน้านี้')}})();return()=>{mounted=false}},[])
 useEffect(()=>{const handler=(event:BeforeUnloadEvent)=>{if(dirty){event.preventDefault();event.returnValue=''}};window.addEventListener('beforeunload',handler);return()=>window.removeEventListener('beforeunload',handler)},[dirty])
 function mutate(doc:Document){setSelected(doc);setDirty(true);setReviewed(false);setResult(null)}
 function updateFaq(change:Partial<Faq>){if(!selected)return;mutate({...selected,faqs:selected.faqs.map((f,i)=>i===faqIndex?{...f,...change}:f)})}
 async function open(doc:Document){if(dirty&&!window.confirm('มีข้อความที่ยังไม่บันทึก ต้องการทิ้งการแก้ไขแล้วเปิดเอกสารอื่นหรือไม่?'))return;await run(async()=>choose(await api<Document>('admin/documents/'+doc.id)))}
 async function upload(){if(!file)return;if(dirty&&!window.confirm('มีข้อความที่ยังไม่บันทึก ต้องการออกจากรายการนี้หรือไม่?'))return;await run(async()=>{
  if(file.size>10*1024*1024)throw Error('ไฟล์ต้องไม่เกิน 10 MB')
  const encoded=await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('อ่านไฟล์ไม่ได้'));reader.readAsDataURL(file)})
  choose(await api<Document>('admin/documents',{name:file.name,year,category,file:encoded}));await refresh();setNotice('นำเข้าแล้ว เอกสารยังไม่ถูกใช้ตอบจนกว่าจะตรวจและอนุมัติ');setFile(null);if(fileInput.current)fileInput.current.value=''
 })}
 async function save(){if(!selected)return;await run(async()=>{const saved=await api<Document>(`admin/documents/${selected.id}/save`,selected);choose(saved);await refresh();setNotice('บันทึกเป็นฉบับร่างแล้ว กรุณาตรวจและอนุมัติก่อนใช้ตอบ')})}
 async function approve(){if(!selected)return;await run(async()=>{const saved=await api<Document>(`admin/documents/${selected.id}/approve`,{revision:selected.revision,reviewed,note});choose(saved);await refresh();setNotice('อนุมัติแล้ว หน้าแชตสามารถใช้คำตอบที่เปิดไว้ในเอกสารนี้ได้')})}
 async function disable(){if(!selected)return;await run(async()=>{choose(await api<Document>(`admin/documents/${selected.id}/disable`,{revision:selected.revision}));await refresh();setNotice('หยุดใช้เอกสารแล้ว ระบบจะไม่ค้นคำตอบจากฉบับนี้')})}
 async function test(question:string){await run(async()=>{setTestQuestion(question);setResult(await api<ChatResult>('chat',{question,year:selected?.year||2570}))})}
 async function download(){if(!selected)return;await run(async()=>{const response=await fetch(`/api/admin/documents/${selected.id}/original`,{headers:{'X-Admin-Token':token.current}});if(!response.ok)throw Error('ดาวน์โหลดต้นฉบับไม่ได้ กรุณารีเฟรชหน้า');const url=URL.createObjectURL(await response.blob());const link=document.createElement('a');link.href=url;link.download=selected.name;link.click();window.setTimeout(()=>URL.revokeObjectURL(url),60000)})}
 const unit=selected?.units[unitIndex]
 const faq=selected?.faqs[faqIndex]

 return <div className="admin-page"><header className="admin-header"><div><a href="/">← กลับหน้าแชต</a><h1>ห้องจัดการเอกสาร <span aria-hidden="true">🌷</span></h1><p>ครูเอกฤทธิ์ ลิขิตธนานันท์ · ผู้ดูแลคนเดียว</p></div><span className="local-badge">ทดลองบนเครื่องครู</span></header>
 <main className="admin-main"><div className="admin-local-notice"><strong>โหมดเฉพาะเครื่องนี้ — ยังไม่มีบัญชีเข้าสู่ระบบสำหรับเว็บไซต์สาธารณะ</strong><p>ข้อมูลเก็บในคอมเครื่องนี้ ไม่ได้ส่งไป Google Drive หรือ AI ผู้ที่ใช้เครื่องนี้เข้าหน้าผู้ดูแลได้ จึงยังห้ามเปิดระบบนี้ให้คนภายนอก</p></div>
 {error&&<div className="admin-error" role="alert">{error}</div>}{notice&&<div className="admin-success" role="status">{notice}</div>}
 <div className="admin-layout"><aside><section className="admin-panel"><h2>1. เพิ่มเอกสาร</h2><label htmlFor="upload-year">ปีการศึกษาที่ใช้ข้อมูลนี้</label><Input id="upload-year" type="number" min="2500" max="2700" value={year} onChange={e=>setYear(Number(e.target.value))}/><label htmlFor="upload-category">ประเภท</label><select id="upload-category" value={category} onChange={e=>setCategory(e.target.value)}>{categories.map(x=><option key={x}>{x}</option>)}</select><label htmlFor="upload-file">เลือก PDF หรือ CSV</label><input className="sr-only" ref={fileInput} id="upload-file" type="file" accept=".pdf,.csv" onChange={e=>setFile(e.target.files?.[0]||null)}/><Button type="button" variant="outline" disabled={busy} onClick={()=>fileInput.current?.click()}>เลือกไฟล์จากเครื่อง</Button><p className="admin-help">{file?file.name:'ยังไม่ได้เลือกไฟล์'}</p><p className="admin-help">ไม่เกิน 10 MB · PDF ไม่เกิน 60 หน้า<br/>CSV ใช้คอลัมน์ “คำถาม” และ “คำตอบ”</p><Button disabled={!ready||busy||!file} onClick={()=>void upload()}>{busy?'กำลังดำเนินการ…':'เพิ่มเอกสาร'}</Button></section>
 <section className="admin-panel"><h2>เอกสารทั้งหมด ({docs.length})</h2>{docs.length===0&&<p>ยังไม่มีเอกสาร เริ่มด้วยปุ่มเพิ่มเอกสารด้านบน</p>}<div className="document-list">{docs.map(doc=><button className={doc.id===selected?.id?'selected':''} type="button" disabled={busy} key={doc.id} onClick={()=>void open(doc)}><strong>{doc.name}</strong><span>ปี {doc.year} · {doc.category}</span><span className={'status-'+doc.status}>{statuses[doc.status]} · {doc.count} คำตอบ</span></button>)}</div></section></aside>
 <section className="admin-panel editor">{!selected?<div className="admin-empty"><span aria-hidden="true">📂</span><h2>เลือกเอกสารเพื่อเริ่มตรวจ</h2><p>ตรวจข้อความ → จัดคำถาม–คำตอบ → บันทึก → อนุมัติ</p><p>PDF ที่เป็นภาพต้องตรวจเทียบต้นฉบับและเติมข้อความเองในรุ่นนี้</p></div>:<>
 <div className="editor-heading"><div><h2>{selected.name}</h2><p>รุ่นที่ {selected.revision} · <span className={'status-'+selected.status}>{statuses[selected.status]}</span>{dirty?' · มีการแก้ไขที่ยังไม่บันทึก':''}</p></div><Button variant="outline" disabled={busy} onClick={()=>void download()}>ดาวน์โหลดต้นฉบับเพื่อตรวจเทียบ</Button></div>
 <fieldset disabled={busy}><div className="admin-fields"><div><label htmlFor="doc-year">ปีการศึกษาที่ใช้ตอบ</label><Input id="doc-year" type="number" min="2500" max="2700" value={selected.year} onChange={e=>mutate({...selected,year:Number(e.target.value)})}/></div><div><label htmlFor="doc-category">ประเภทเอกสาร</label><select id="doc-category" value={selected.category} onChange={e=>mutate({...selected,category:e.target.value})}>{categories.map(x=><option key={x}>{x}</option>)}</select></div></div>
 {selected.warnings.length>0&&<div className="extraction-warning"><strong>จุดที่ต้องตรวจ</strong><ul>{selected.warnings.map((x,i)=><li key={i}>{x}</li>)}</ul></div>}
 <h3>2. ตรวจข้อความที่อ่านได้</h3><label htmlFor="unit-select">เลือกหน้า / แถว</label><select id="unit-select" value={unitIndex} onChange={e=>setUnitIndex(Number(e.target.value))}>{selected.units.map((u,i)=><option key={u.locator} value={i}>{u.locator}{u.image?' · ต้องตรวจภาพ':''}</option>)}</select>
 {unit&&<><label htmlFor="unit-text">ข้อความสำหรับตรวจทาน (แก้ได้ ต้นฉบับจะยังถูกเก็บไว้)</label><textarea id="unit-text" rows={8} value={unit.text} onChange={e=>mutate({...selected,units:selected.units.map((u,i)=>i===unitIndex?{...u,text:e.target.value}:u)})}/><details><summary>ดูข้อความที่ดึงจากต้นฉบับก่อนแก้</summary><pre>{unit.original||'หน้านี้ดึงข้อความไม่ได้ กรุณาตรวจจาก PDF ต้นฉบับ'}</pre></details></>}
 <h3>3. จัดคำถาม–คำตอบที่อนุญาตให้แสดง</h3><p className="admin-help">ระบบตอบเฉพาะข้อความในช่องคำตอบนี้ ไม่สร้างคำตอบจาก PDF เอง แก้ปีในคำตอบเมื่อมีหลักฐานยืนยัน และเลือกหน้า/แถวให้ตรวจย้อนกลับได้</p>
 <div className="faq-toolbar"><select aria-label="เลือกรายการคำถาม" value={selected.faqs.length?faqIndex:''} onChange={e=>setFaqIndex(Number(e.target.value))}>{!selected.faqs.length&&<option value="">ยังไม่มีคำถาม</option>}{selected.faqs.map((f,i)=><option key={f.id} value={i}>{i+1}. {f.question||'คำถามใหม่'}{f.enabled?'':' (ไม่ใช้ตอบ)'}</option>)}</select><Button type="button" variant="outline" onClick={()=>{mutate({...selected,faqs:[...selected.faqs,{id:crypto.randomUUID(),question:'',answer:'',locator:unit?.locator||selected.units[0].locator,enabled:true}]});setFaqIndex(selected.faqs.length)}}>＋ เพิ่มคำถาม</Button></div>
 {faq&&<div className="faq-editor"><label htmlFor="faq-question">คำถาม</label><Input id="faq-question" value={faq.question} maxLength={500} onChange={e=>updateFaq({question:e.target.value})}/><label htmlFor="faq-answer">คำตอบที่ตรวจแล้ว</label><textarea id="faq-answer" rows={6} value={faq.answer} maxLength={10000} onChange={e=>updateFaq({answer:e.target.value})}/><label htmlFor="faq-locator">หน้า / แถวที่ใช้เป็นหลักฐาน (แสดงเฉพาะหลังบ้าน)</label><select id="faq-locator" value={faq.locator} onChange={e=>updateFaq({locator:e.target.value})}>{selected.units.map(u=><option key={u.locator}>{u.locator}</option>)}</select><label className="checkbox-label"><input type="checkbox" checked={faq.enabled} onChange={e=>updateFaq({enabled:e.target.checked})}/>เปิดใช้คำถามนี้เมื่ออนุมัติเอกสาร</label></div>}
 <div className="save-bar"><Button type="button" disabled={!dirty} onClick={()=>void save()}>บันทึกฉบับร่าง</Button><p>การบันทึกจะหยุดใช้คำตอบของฉบับนี้จนกว่าจะอนุมัติใหม่</p></div>
 <div className="approval-panel"><h3>4. อนุมัติให้ใช้ตอบ</h3><label htmlFor="approval-note">หมายเหตุการตรวจ / ยืนยันปี</label><textarea id="approval-note" rows={2} maxLength={2000} value={note} onChange={e=>setNote(e.target.value)} placeholder="เช่น ตรวจเทียบต้นฉบับแล้ว และยืนยันใช้เกณฑ์นี้สำหรับปี 2570"/><label className="checkbox-label"><input type="checkbox" checked={reviewed} disabled={dirty} onChange={e=>setReviewed(e.target.checked)}/>ตรวจปี ตัวเลข คำตอบ และส่วนที่เป็นภาพเทียบต้นฉบับแล้ว</label><div className="admin-actions"><Button type="button" disabled={dirty||!reviewed||!note.trim()||selected.status==='approved'} onClick={()=>void approve()}>อนุมัติให้ใช้ตอบ</Button><Button variant="outline" type="button" disabled={dirty||selected.status!=='approved'} onClick={()=>void disable()}>หยุดใช้เอกสารนี้</Button></div>{dirty&&<p>บันทึกฉบับร่างก่อน จึงจะอนุมัติได้</p>}</div></fieldset>
 <div className="admin-test"><h3>ลองถามจากข้อมูลที่อนุมัติแล้ว</h3><p className="admin-help">ค้นทุกเอกสารที่อนุมัติสำหรับปี {selected.year} — ฉบับร่างจะไม่ถูกใช้</p><form onSubmit={e=>{e.preventDefault();void test(testQuestion)}}><Input aria-label="คำถามทดสอบ" value={testQuestion} onChange={e=>setTestQuestion(e.target.value)} required maxLength={500} placeholder="พิมพ์คำถามที่จะลอง"/><Button disabled={busy}>ทดสอบ</Button></form>{result&&<div className="test-result"><p>{result.answer}</p>{result.suggestions.map(q=><button disabled={busy} type="button" key={q} onClick={()=>void test(q)}>{q}</button>)}</div>}</div>
 </> }</section></div></main></div>
}
