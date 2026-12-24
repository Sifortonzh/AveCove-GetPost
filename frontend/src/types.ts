export type SubjectCode = '101' | '201' | '306'
export type Status = 'todo' | 'doing' | 'done'
export type Priority = 'P0' | 'P1' | 'P2' | 'P3'
export type Subject = { code: SubjectCode; name: string; label: string; modules: string[] }
export type TaskInput = {
  title: string; description_md: string; subject_code: SubjectCode; priority: Priority
  estimated_minutes: number; scheduled_for: string; status: Status
}
export type Task = TaskInput & {
  fixed:boolean; target:number; actual:number; unit:string; minutes:number; rule_id:string|null; needs_review:boolean;
  id: string; version: number; created_at: string; updated_at: string
  origin: string; completed_at: string | null; postpone_count: number
}
export const states = [
  { key: 'todo', label: '待办' }, { key: 'doing', label: '进行中' }, { key: 'done', label: '已完成' }
] as const
export const subjectLabels: Record<SubjectCode, string> = { '306': '西综', '201': '英语一', '101': '政治' }

export function shanghaiDay() {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
}
export function nextDay(day: string) {
  const date = new Date(day + 'T12:00:00Z')
  date.setUTCDate(date.getUTCDate() + 1)
  return date.toISOString().slice(0, 10)
}
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch('/api' + path, {
    ...options,
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-GoPost-Request': '1', ...options.headers }
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : '操作失败，请检查输入后重试')
  }
  if (response.headers.get('Content-Type')?.includes('text/markdown')) return await response.text() as T
  return response.json()
}
