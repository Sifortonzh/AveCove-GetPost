<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Connect from './Connect.vue'
import Countdown from './Countdown.vue'
import TaskCard from './TaskCard.vue'
import { api, nextDay, shanghaiDay, states, subjectLabels } from './types'
import type { Subject, SubjectCode, Task, TaskInput } from './types'

import {defineAsyncComponent} from 'vue'
const Memory=defineAsyncComponent(()=>import('./Memory.vue'))
const route = useRoute()
const router = useRouter()
const target = ref('')
const subjects = ref<Subject[]>([])
const tasks = ref<Task[]>([])
const authenticated = ref(false)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const password = ref('')
const view = ref<'board' | 'list' | 'markdown'>('board')
const filter = ref<SubjectCode | ''>('')
const markdown = ref('')
const markdownError = ref('')
const markdownLoading = ref(false)
let markdownRequest = 0
const today = ref(shanghaiDay())
const theme = ref(localStorage.getItem('gopost-theme') || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'))
const dialog = ref<HTMLDialogElement>()
const loginDialog = ref<HTMLDialogElement>()
const editing = ref<Task | null>(null)
const form = ref<TaskInput>(blank())
const editorError = ref('')
const postponeDate = ref('')
const deleting = ref(false)
const eventHistory = ref<{ actor:string; action: string; created_at: string }[]>([])
const historyVisible = ref(false)
const subject = computed(() => subjects.value.find(item => item.code === route.params.code))
const home = computed(() => route.path === '/')
const taskPage = computed(() => route.path === '/tasks')
const todayTasks = computed(() => tasks.value.filter(task => task.scheduled_for === today.value || (task.fixed && task.status !== 'done' && task.scheduled_for < today.value)))
const frequency = ref('once')
const days = ref('1')
const interval = ref(2)
const until = ref('')
const policy = ref('record')
const quantity = ref(0)
const measured = ref(0)
const unit = ref('')
const minutes = ref(0)
const requestKey = ref('')
async function write(tool:string,data:object) {
  return api('/v1/'+tool,{method:'POST',headers:{'Idempotency-Key':requestKey.value},body:JSON.stringify(data)})
}
async function track(skip=false){
  const t=editing.value
  if(!t)return
  busy.value=true
  try{
    await write(skip?'skip_task':'record_task_progress',{id:t.id,version:t.version,actual:measured.value,minutes:minutes.value})
    dialog.value?.close()
    await refresh()
  }catch(e){editorError.value=message(e)}
  finally{busy.value=false}
}
const todayDone = computed(() => todayTasks.value.filter(task => task.status === 'done').length)
const todayMinutes = computed(() => todayTasks.value.reduce((sum, task) => sum + task.estimated_minutes, 0))
const todayRemaining = computed(() => todayTasks.value.filter(task => task.status !== 'done').reduce((sum, task) => sum + task.estimated_minutes, 0))
const overdue = computed(() => tasks.value.filter(task => task.scheduled_for < today.value && task.status !== 'done'))
const visibleTasks = computed(() => tasks.value.filter(task => !filter.value || task.subject_code === filter.value))
const subjectTasks = computed(() => tasks.value.filter(task => task.subject_code === subject.value?.code))
const dateLabel = computed(() => new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long', timeZone: 'Asia/Shanghai' }).format(new Date(today.value + 'T12:00:00+08:00')))
let dayTimer: number

function blank(code: SubjectCode = '306'): TaskInput {
  return { title: '', description_md: '', subject_code: code, priority: 'P2', estimated_minutes: 30, scheduled_for: shanghaiDay(), status: 'todo' }
}

function inputOf(task: Task): TaskInput {
  const { title, description_md, subject_code, priority, estimated_minutes, scheduled_for, status } = task
  return { title, description_md, subject_code, priority, estimated_minutes, scheduled_for, status }
}

async function refresh() {
  const session = await api<{ authenticated: boolean }>('/session')
  authenticated.value = session.authenticated
  tasks.value = authenticated.value ? await api<Task[]>('/tasks') : []
  if (view.value === 'markdown' && authenticated.value) await refreshMarkdown()
}

async function init() {
  loading.value = true
  error.value = ''
  try {
    const [config, catalog] = await Promise.all([api<{ target: string }>('/config/public'), api<Subject[]>('/subjects')])
    target.value = config.target
    subjects.value = catalog
    await refresh()
  } catch (e) { error.value = message(e) }
  finally { loading.value = false }
}
function message(e: unknown) { return e instanceof Error ? e.message : '操作失败' }
function applyTheme() {
  document.documentElement.dataset.theme = theme.value
  localStorage.setItem('gopost-theme', theme.value)
}
watch(theme, applyTheme, { immediate: true })
onMounted(() => {
  void init()
  dayTimer = window.setInterval(() => { if(today.value!==shanghaiDay()){ today.value=shanghaiDay(); void refresh() } }, 15000)
})
onUnmounted(() => clearInterval(dayTimer))
watch([view, filter], () => { if (view.value === 'markdown' && authenticated.value) void refreshMarkdown() })
watch(() => route.path, () => { error.value = '' })

function openLogin() { error.value = ''; password.value = ''; loginDialog.value?.showModal() }
async function login() {
  busy.value = true
  error.value = ''
  try {
    await api('/login', { method: 'POST', body: JSON.stringify({ password: password.value }) })
    password.value = ''
    loginDialog.value?.close()
    await refresh()
  } catch (e) { error.value = message(e) }
  finally { busy.value = false }
}
async function logout() {
  try { await api('/logout', { method: 'POST' }); tasks.value = []; markdown.value = ''; markdownRequest++; markdownLoading.value = false; authenticated.value = false }
  catch (e) { error.value = message(e) }
}
function openEditor(task?: Task, code?: SubjectCode) {
  if (!authenticated.value) { openLogin(); return }
  requestKey.value=crypto.randomUUID()
  frequency.value=task?.fixed?'fixed':'once'
  quantity.value=task?.target||0
  measured.value=task?.actual||0
  unit.value=task?.unit||''
  minutes.value=task?.minutes||0
  until.value=''
  editing.value = task || null
  form.value = task ? inputOf(task) : blank(code || subject.value?.code || filter.value || '306')
  postponeDate.value = nextDay(task && task.scheduled_for > today.value ? task.scheduled_for : today.value)
  editorError.value = ''
  deleting.value = false
  historyVisible.value = false
  eventHistory.value = []
  dialog.value?.showModal()
}
async function save() {
  busy.value = true
  editorError.value = ''
  try {
    const task = editing.value
    const input={...form.value,fixed:frequency.value==='fixed',target:quantity.value,unit:unit.value}
    if(task) {
      await api('/tasks/'+task.id,{method:'PATCH',body:JSON.stringify({...input,version:task.version})})
    }else if(['once','fixed'].includes(frequency.value)){
      await write('create_tasks',{tasks:[input]})
    }else{
      await write('create_recurring_task',{task:input,frequency:frequency.value,days:days.value.split(',').map(Number),interval:interval.value,end:until.value||null,policy:policy.value})
    }
    dialog.value?.close()
    await refresh()
  } catch (e) { editorError.value = message(e); await refresh().catch(() => {}) }
  finally { busy.value = false }
}
async function toggle(task: Task) {
  busy.value = true
  error.value = ''
  try {
    await api('/tasks/' + task.id, { method: 'PATCH', body: JSON.stringify({ ...inputOf(task), status: task.status === 'done' ? 'todo' : 'done', version: task.version }) })
    await refresh()
  } catch (e) { error.value = message(e); await refresh().catch(() => {}) }
  finally { busy.value = false }
}
async function act(action: 'delete' | 'postpone') {
  if (!editing.value) return
  busy.value = true
  editorError.value = ''
  try {
    const task = editing.value
    if (action === 'delete') await api('/tasks/' + task.id, { method: 'DELETE', body: JSON.stringify({ version: task.version }) })
    else await api('/tasks/' + task.id + '/postpone', { method: 'POST', body: JSON.stringify({ version: task.version, scheduled_for: postponeDate.value }) })
    dialog.value?.close()
    await refresh()
  } catch (e) { editorError.value = message(e); await refresh().catch(() => {}) }
  finally { busy.value = false }
}
async function history() {
  if (!editing.value) return
  try { eventHistory.value = await api('/tasks/' + editing.value.id + '/events'); historyVisible.value = true }
  catch (e) { editorError.value = message(e) }
}
async function refreshMarkdown() {
  const request = ++markdownRequest
  markdownError.value = ''
  markdownLoading.value = true
  try {
    const content = await api<string>('/exports/tasks.md' + (filter.value ? '?subject=' + filter.value : ''))
    if (request === markdownRequest) markdown.value = content
  } catch (e) {
    if (request === markdownRequest) { markdown.value = ''; markdownError.value = message(e) }
  } finally {
    if (request === markdownRequest) markdownLoading.value = false
  }
}
async function download() {
  await refreshMarkdown()
  if (markdownError.value || markdownLoading.value) return
  const url = URL.createObjectURL(new Blob([markdown.value], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'gopost-tasks.md'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
function counts(code: SubjectCode) {
  const list = tasks.value.filter(task => task.subject_code === code)
  return { all: list.length, done: list.filter(task => task.status === 'done').length }
}
const actionLabels: Record<string, string> = { create: '创建', update: '编辑', complete: '完成', postpone: '延期', delete: '删除' }
</script>

<template>
  <header class="topbar">
    <div class="header-inner">
      <RouterLink class="brand" to="/"><span class="brand-mark">G<span></span></span><span>AveCove <b>GoPost</b></span></RouterLink>
      <nav class="desktop-nav" aria-label="主导航">
        <RouterLink to="/" :class="{ active: home }">工作台</RouterLink>
        <RouterLink to="/tasks" :class="{ active: taskPage }">任务</RouterLink>
        <RouterLink to="/subjects" :class="{ active: route.path.startsWith('/subjects') }">学科</RouterLink>
      <RouterLink to="/notes">笔记</RouterLink><RouterLink to="/connect">连接</RouterLink>
      </nav>
      <div class="header-actions">
        <button class="icon-button" :aria-label="theme === 'dark' ? '切换浅色主题' : '切换深色主题'" @click="theme = theme === 'dark' ? 'light' : 'dark'">{{ theme === 'dark' ? '☀' : '☾' }}</button>
        <button v-if="!authenticated" class="button secondary login" @click="openLogin">登录</button>
        <button v-else class="button secondary login" @click="logout">退出</button>
      </div>
    </div>
  </header>
  <main class="workspace">
    <div v-if="error && !loginDialog?.open" class="notice" role="alert">{{ error }} <button class="text-button" @click="init">重试</button></div>
    <div v-if="loading" class="empty">正在加载工作台…</div>
    <template v-else-if="route.path==='/notes'">
      <Memory v-if="authenticated" :tasks="tasks" @changed="refresh"/><button v-else class="button primary" @click="openLogin">登录工作台</button>
    </template>
    <template v-else-if="route.path==='/connect'">
      <Connect v-if="authenticated"/><button v-else class="button primary" @click="openLogin">登录工作台</button>
    </template>
    <template v-else-if="home">
      <Countdown v-if="target" :target="target" />
      <section class="home-section">
        <div class="section-heading"><div><p class="date-label">{{ dateLabel }}</p><h2>今日任务</h2></div><button class="button primary" @click="openEditor()">＋ 新建任务</button></div>
        <div v-if="!authenticated" class="panel empty"><h3>你的学习工作台</h3><p>登录后查看和管理个人任务。</p><button class="button primary" @click="openLogin">登录工作台</button></div>
        <template v-else>
          <div class="stats">
            <div class="stat"><span>任务完成</span><strong>{{ todayDone }}<small> / {{ todayTasks.length }}</small></strong><div class="progress"><i :style="{ width: (todayTasks.length ? todayDone / todayTasks.length * 100 : 0) + '%' }"></i></div></div>
            <div class="stat"><span>计划耗时</span><strong>{{ todayMinutes }} <small>分钟</small></strong></div>
            <div class="stat"><span>剩余预计耗时</span><strong>{{ todayRemaining }} <small>分钟</small></strong></div>
          </div>
          <div v-if="overdue.length" class="overdue">有 {{ overdue.length }} 项遗留任务 <RouterLink to="/tasks">查看任务</RouterLink></div>
          <div v-if="todayTasks.length" class="panel task-stack"><TaskCard v-for="task in todayTasks" :key="task.id" :task="task" :busy="busy" @edit="openEditor" @toggle="toggle" /></div>
          <div v-else class="panel empty compact"><h3>今天还没有任务</h3><p>安排一项学习任务，开始今天的计划。</p></div>
        </template>
      </section>
      <section class="home-section">
        <div class="section-heading"><h2>三大学科</h2><RouterLink class="text-button" to="/subjects">全部学科</RouterLink></div>
        <div class="subject-grid">
          <RouterLink v-for="item in subjects" :key="item.code" :to="'/subjects/' + item.code" class="subject-card" :class="'s' + item.code">
            <span class="subject-code">{{ item.code }}</span><h3>{{ item.label }}</h3><p>{{ item.name }}</p>
            <span class="subject-foot" v-if="authenticated">{{ counts(item.code).done }} / {{ counts(item.code).all }} 项任务完成</span>
            <span class="subject-foot" v-else>进入学科</span>
          </RouterLink>
        </div>
      </section>
    </template>

    <template v-else-if="taskPage">
      <div class="page-heading"><div><h1>任务</h1><p>统一管理学习任务</p></div><button class="button primary" @click="openEditor()">＋ 新建任务</button></div>
      <div v-if="!authenticated" class="panel empty"><h3>登录后查看任务</h3><button class="button primary" @click="openLogin">登录工作台</button></div>
      <template v-else>
        <div class="toolbar">
          <div class="segmented" aria-label="任务视图"><button v-for="option in [{id:'board',label:'看板'},{id:'list',label:'列表'},{id:'markdown',label:'Markdown'}]" :key="option.id" :class="{selected:view === option.id}" @click="view = option.id as typeof view">{{ option.label }}</button></div>
          <select v-model="filter" aria-label="筛选学科"><option value="">所有学科</option><option v-for="item in subjects" :key="item.code" :value="item.code">{{ item.label }}</option></select>
        </div>
        <div v-if="view === 'board'" class="board">
          <section v-for="state in states" :key="state.key" class="board-column">
            <div class="column-title"><span class="state-dot" :class="state.key"></span><h2>{{ state.label }}</h2><span>{{ visibleTasks.filter(task => task.status === state.key).length }}</span></div>
            <TaskCard v-for="task in visibleTasks.filter(task => task.status === state.key)" :key="task.id" :task="task" :busy="busy" @edit="openEditor" @toggle="toggle" />
            <div v-if="!visibleTasks.some(task => task.status === state.key)" class="column-empty">暂无{{ state.label }}任务</div>
          </section>
        </div>
        <div v-else-if="view === 'list'" class="panel task-stack">
          <TaskCard v-for="task in visibleTasks" :key="task.id" :task="task" :busy="busy" @edit="openEditor" @toggle="toggle" />
          <div v-if="!visibleTasks.length" class="empty compact">暂无任务</div>
        </div>
        <section v-else class="panel markdown-panel">
          <div class="section-heading"><h2>Markdown</h2><button class="button secondary" :disabled="markdownLoading" @click="download">下载 .md</button></div>
          <div v-if="markdownError" class="notice">{{ markdownError }} <button @click="refreshMarkdown">重试</button></div>
          <div v-else-if="markdownLoading" class="empty compact" role="status">正在生成 Markdown…</div><pre v-else>{{ markdown }}</pre>
        </section>
      </template>
    </template>

    <template v-else-if="subject">
      <div class="page-heading subject-heading" :class="'s' + subject.code"><div><RouterLink class="text-button" to="/subjects">‹ 学科</RouterLink><h1>{{ subject.label }} <span>{{ subject.code }}</span></h1><p>{{ subject.name }}</p></div><button class="button primary" @click="openEditor(undefined, subject.code)">＋ 新建任务</button></div>
      <section class="home-section"><div class="section-heading"><h2>学科模块</h2></div><div class="module-grid"><div v-for="module in subject.modules" :key="module" class="panel module">{{ module }}</div></div></section>
      <section class="home-section">
        <div class="section-heading"><h2>学科任务</h2><span v-if="authenticated" class="muted">{{ subjectTasks.filter(task=>task.status==='done').length }} / {{ subjectTasks.length }} 完成</span></div>
        <div v-if="!authenticated" class="panel empty compact"><p>登录后查看个人学科任务。</p><button class="button secondary" @click="openLogin">登录</button></div>
        <div v-else class="panel task-stack"><TaskCard v-for="task in subjectTasks" :key="task.id" :task="task" :busy="busy" @edit="openEditor" @toggle="toggle" /><div v-if="!subjectTasks.length" class="empty compact">本学科暂未安排任务</div></div>
      </section>
    </template>
    <template v-else>
      <div class="page-heading"><div><h1>学科</h1><p>聚焦三科，逐步推进。</p></div></div>
      <div class="subject-grid"><RouterLink v-for="item in subjects" :key="item.code" :to="'/subjects/' + item.code" class="subject-card" :class="'s' + item.code"><span class="subject-code">{{ item.code }}</span><h3>{{ item.label }}</h3><p>{{ item.name }}</p><span class="subject-foot">{{ authenticated ? counts(item.code).done + ' / ' + counts(item.code).all + ' 项任务完成' : '进入学科' }}</span></RouterLink></div>
    </template>
  </main>
  <nav class="mobile-nav" aria-label="移动端主导航">
    <RouterLink to="/" :class="{active: home}"><span>⌂</span>工作台</RouterLink>
    <RouterLink to="/tasks" :class="{active: taskPage}"><span>☷</span>任务</RouterLink>
    <RouterLink to="/subjects" :class="{active: route.path.startsWith('/subjects')}"><span>▤</span>学科</RouterLink>
    <RouterLink to="/notes">笔记</RouterLink><RouterLink to="/connect"><span>⚙</span>连接</RouterLink>
  </nav>

  <dialog ref="loginDialog"><form @submit.prevent="login" class="modal"><div class="section-heading"><h2>登录 GoPost</h2><button type="button" class="icon-button" aria-label="关闭" @click="loginDialog?.close()">×</button></div><label>访问密码<input type="password" v-model="password" required autocomplete="current-password" autofocus /></label><p v-if="error" class="notice" role="alert">{{ error }}</p><button :disabled="busy" class="button primary" type="submit">{{ busy ? '登录中…' : '登录' }}</button></form></dialog>

  <dialog ref="dialog"><form class="modal" @submit.prevent="save">
    <div class="section-heading"><h2>{{ editing ? '编辑任务' : '新建任务' }}</h2><button type="button" class="icon-button" aria-label="关闭" @click="dialog?.close()">×</button></div>
    <label>任务名称<input v-model="form.title" required maxlength="200" placeholder="输入学习任务" autofocus /></label>
    <div class="form-grid"><label>学科<select v-model="form.subject_code"><option v-for="item in subjects" :key="item.code" :value="item.code">{{ item.label }}</option></select></label><label>优先级<select v-model="form.priority"><option v-for="priority in ['P0','P1','P2','P3']" :key="priority">{{ priority }}</option></select></label></div>
    <div class="form-grid"><label>预计耗时（分钟）<input v-model.number="form.estimated_minutes" type="number" min="0" max="1440" required /></label><label>计划日期<input type="date" v-model="form.scheduled_for" required /></label></div>
    <label>状态<select v-model="form.status"><option v-for="state in states" :key="state.key" :value="state.key">{{ state.label }}</option></select></label>
    <label v-if="!editing">任务类型<select v-model="frequency"><option value="once">普通</option><option value="fixed">固定</option><option value="daily">每日</option><option value="weekly">每周</option><option value="monthly">每月</option><option value="interval">间隔</option></select></label>
    <template v-if="!['once','fixed'].includes(frequency)">
      <label v-if="['weekly','monthly'].includes(frequency)">日期（英文逗号分隔，周一为 1）<input v-model="days"/></label>
      <label v-if="frequency==='interval'">每隔几天<input type="number" v-model.number="interval" min="1" max="365"/></label>
      <label>结束日期（留空长期）<input type="date" v-model="until"/></label>
      <label>未完成处理<select v-model="policy"><option value="record">保留记录</option><option value="carry">余量累计</option><option value="ai">待 AI 调整</option></select></label>
    </template>
    <div class="form-grid"><label>目标数量<input type="number" min="0" v-model.number="quantity"/></label><label>单位<input v-model="unit" maxlength="20"/></label></div>
    <template v-if="editing">
      <RouterLink class="text-button" @click="dialog?.close()" :to="{path:'/notes',query:{task:editing.id}}">关联笔记</RouterLink><p>来源 · {{editing.origin}} {{editing.rule_id?'循环实例':''}}</p>
      <template v-if="editing.status!=='done'">
        <div class="form-grid"><label>已完成数量<input type="number" min="0" v-model.number="measured"/></label><label>实际分钟<input type="number" min="0" max="1440" v-model.number="minutes"/></label></div>
        <button type="button" class="button secondary" :disabled="busy" @click="track()">单独记录进度</button>
        <button v-if="editing.rule_id" type="button" class="text-button" @click="track(true)">跳过本次</button>
      </template>
    </template>
    <label>任务备注（Markdown）<textarea v-model="form.description_md" rows="3" maxlength="20000" placeholder="知识点、要求或参考资料"></textarea></label>
    <p v-if="editorError" class="notice" role="alert">{{ editorError }}</p>
    <button class="button primary" :disabled="busy" type="submit">{{ busy ? '保存中…' : '保存任务' }}</button>
    <template v-if="editing">
      <div class="task-actions" v-if="editing.status !== 'done'"><label>延期至<input type="date" v-model="postponeDate" /></label><button class="button secondary" type="button" :disabled="busy" @click="act('postpone')">延期</button></div>
      <div class="task-actions"><button class="text-button" type="button" @click="history">操作记录</button><button class="text-button danger" type="button" @click="deleting = !deleting">删除任务</button></div>
      <div class="notice" v-if="deleting"><p>删除这项任务？操作记录会保留。</p><button class="button danger-button" :disabled="busy" type="button" @click="act('delete')">确认删除</button></div>
      <ul v-if="historyVisible" class="event-list"><li v-for="event in eventHistory" :key="event.created_at">{{event.actor}} · {{ actionLabels[event.action] || event.action }} · {{ new Date(event.created_at).toLocaleString('zh-CN', { timeZone:'Asia/Shanghai' }) }}</li></ul>
    </template>
  </form></dialog>
</template>
