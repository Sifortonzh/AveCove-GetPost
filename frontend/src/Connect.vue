<script setup lang="ts">
import { ref,onMounted } from 'vue'
import { api } from './types'
const tokens = ref<any[]>([])
const rules = ref<any[]>([])
const name = ref('hermes')
const scopes = ref(['read'])
const secret = ref('')
const error = ref('')
const state = ref('')
const url = location.origin + '/api/v1/'
async function load(){
  try{
    tokens.value=await api<any[]>('/agents')
    rules.value=await api<any[]>('/v1/get_recurring_tasks')
    const info=await api<{version:string}>('/health')
    state.value='REST 在线 · '+info.version
  }catch(e){ error.value=String(e) }
}
function copyUrl(){ navigator.clipboard.writeText(url) }
onMounted(load)
async function grant(action:string){
  secret.value=''
  try{
    const res=await api<{token?:string}>('/agents'+action,{method:'POST',body:JSON.stringify({name:name.value,scopes:scopes.value})})
    secret.value=res.token||''
    await load()
  }catch(e){error.value=String(e)}
}
async function ruleEdit(r:any, paused:boolean){
  try{
    await api('/v1/update_recurring_task',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({...r.spec,id:r.id,version:r.version,paused})})
    await load()
  }catch(e){error.value=String(e)}
}
</script>
<template>
<section class="connections">
<h1>连接与集成</h1>
<p v-if="error" class="notice">{{ error }}</p>
<section class="panel">
<h2>REST API · MCP</h2>
<p>{{ state }}</p>
<button class="button secondary" @click="load">重新测试</button>
<button class="button secondary" @click="copyUrl">复制 API 地址</button>
<a class="text-button" href="/api/schema" target="_blank">OpenAPI</a>
<p>MCP 通过本地 stdio 接入。Telegram 消息送达状态需在 Hermes 中验证。</p>
</section>
<section class="panel">
<h2>单独授权</h2>
<select v-model="name"><option value="hermes">Hermes</option><option value="codex">Codex</option></select>
<label v-for="(label,scope) in {read:'查询',write:'任务写入',plan:'循环规则',notes:'笔记'}" :key="scope"><input type="checkbox" :value="scope" v-model="scopes"/> {{ label }}</label>
<button class="button primary" :disabled="!scopes.length" @click="grant('')">创建令牌</button>
<div v-if="secret"><p>仅显示一次，请妥善保存</p><input readonly :value="secret" @focus="($event.target as HTMLInputElement).select()"/><button class="text-button" @click="secret=''">隐藏</button></div>
<div v-for="t in tokens" :key="t.id" class="grant">
<strong>{{t.name}} · {{t.scopes.join(' / ')}}</strong>
<p>最近使用 {{t.used ? new Date(t.used*1000).toLocaleString() : '暂无记录'}} · {{t.revoked?'已撤销':new Date(t.expires*1000).toLocaleDateString()+' 到期'}}</p>
<template v-if="!t.revoked"><button class="text-button" @click="grant('/'+t.id+'/rotate')">换发</button><button class="text-button danger" @click="grant('/'+t.id+'/revoke')">撤销</button></template>
</div>
</section>
<section class="panel"><h2>循环规则</h2>
<p v-if="!rules.length">暂无循环任务</p>
<div v-for="r in rules" :key="r.id" class="grant">{{r.spec.task.title}} · {{r.spec.task.scheduled_for}} 至 {{r.spec.end||'长期'}}
<button class="text-button" @click="ruleEdit(r,!r.spec.paused)">{{r.spec.paused?'恢复':'暂停'}}</button></div>
</section>
</section>
</template>
<style>
.connections{display:grid;gap:18px;max-width:820px;margin:auto;overflow-wrap:anywhere}
.connections .panel{padding:20px;display:flex;flex-wrap:wrap;gap:14px;align-items:center}
.connections :is(h2,p,.grant){width:100%}
.connections input:not([type=checkbox]){width:100%;min-width:0}
.grant{padding-top:12px;border-top:1px solid var(--border)}
</style>
