import { useEffect, useState } from 'react'

// Count calendar days in Thailand. No examination time has been supplied.
export function daysUntilExam(now: Date): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Bangkok', year: 'numeric', month: 'numeric', day: 'numeric',
  }).formatToParts(now)
  const value = (name: string) => Number(parts.find(part => part.type === name)?.value)
  const today = Date.UTC(value('year'), value('month') - 1, value('day'))
  return Math.round((Date.UTC(2027, 2, 28) - today) / 86_400_000)
}

export default function ExamCountdown() {
  const [days, setDays] = useState(() => daysUntilExam(new Date()))
  useEffect(() => {
    const update = () => setDays(daysUntilExam(new Date()))
    const timer = window.setInterval(update, 30_000)
    document.addEventListener('visibilitychange', update)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', update)
    }
  }, [])
  return <div className="exam-countdown" role="status" aria-live="polite">
    <span className="exam-emoji" aria-hidden="true">{days < 0 ? '🌷' : '⏰'}</span>
    <div><p className="exam-label">สอบห้องเรียนปกติ ม.4 ปี 2570</p>
      <p className="exam-days">{days > 0 ? <>อีก <strong>{days}</strong> วัน ถึงวันสอบ <span aria-hidden="true">✦</span></> : days === 0 ? 'วันนี้วันสอบ สู้ ๆ นะ! ♡' : 'ผ่านวันสอบแล้ว ♡'}</p>
      <p className="exam-date">28 มีนาคม 2570 · นับตามวันที่ประเทศไทย</p>
    </div>
  </div>
}
