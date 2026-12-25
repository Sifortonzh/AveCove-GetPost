<script setup lang="ts">
import { ref,computed,onMounted } from 'vue'
import { Marked } from 'marked'
import DOMPurify from 'dompurify'
import katex from 'marked-katex-extension'
import 'katex/dist/katex.min.css'
import { api,shanghaiDay } from './types'
import type {Task} from './types'
const props=defineProps<{tasks:Task[]}>()
const emit=defineEmits<{changed:[]}>()
const markdown=new Marked(katex({throwOnError:false,trust:false}))
const text=ref('')
const preview=ref(false)
const rendered=computed(()=>DOMPurify.sanitize(markdown.parse(text.value,{async:false}),{FORBID_TAGS:['img','video','audio','style','iframe'],FORBID_ATTR:['style']}))
const inbox=ref<any[]>([])
const reports=ref<any[]>([])
const notes=ref<any[]>([])
const links=ref<string[]>([])
const selected=ref<any>(null)
const source=ref('')
import {useRoute} from 'vue-router'
const task=ref(String(useRoute().query.task||''))
const q=ref('')
const category=ref('')
const message=ref('')
const connection=ref('尚未测试')
const next=ref('')
const kind=ref('每日学习记录')
const start=ref(shanghaiDay())
const end=ref(shanghaiDay())
const subject=ref('306')
const pending=ref(false)
const key=ref('')
const last=ref('')
const prefix='/v1/memory/'
async function load(){
  inbox.value=await api<any[]>(prefix+'inbox')
  reports.value=await api<any[]>(prefix+'reports')
}
async function search(page=''){
  try{
    const res=await api<any>(prefix+'search_memos?'+new URLSearchParams({q:q.value,tag:category.value,page}))
    notes.value=page?[...notes.value,...res.items]:res.items
    next.value=res.next
    connection.value='查询成功 · '+new Date(res.synced).toLocaleString()
  }catch(e){connection.value=String(e)}
}
onMounted(()=>{void related();load().catch(e=>message.value=String(e));void search()})
function edit(content='',memo:any=null,id=''){
  selected.value=memo
  text.value=content
  source.value=id
  preview.value=false
  message.value=''
}
async function related(){
  try{links.value=task.value?await api<string[]>(prefix+'get_task_memos?task_id='+task.value):[]}
  catch(e){message.value=String(e)}
}
async function open(name:string){
  try{const memo=await api<any>(prefix+'get_memo?name='+encodeURIComponent(name));edit(memo.content,memo)}
  catch(e){message.value=String(e)}
}
async function save(tool:string,extra:Record<string,unknown>={}){
  if(pending.value)return
  pending.value=true
  try{
    let data:Record<string,unknown>={content:text.value,...extra}
    if(tool==='create_tasks'){
      data={tasks:[{title:text.value.trim().split('\n')[0].slice(0,200),description_md:text.value,subject_code:subject.value}],inbox_id:source.value||undefined}
    }else if(tool==='create_memo'){
      data={content:text.value+(category.value?'\n\n#GoPost/'+category.value:''),task_id:task.value||undefined,inbox_id:source.value||undefined}
    }else if(tool==='update_memo'){
      if(!confirm('使用当前编辑内容替换这条笔记？'))return
      data={...data,name:selected.value.name,updateTime:selected.value.updateTime,revision:selected.value.revision,replace:true}
    }else if(tool==='archive_report'){
      data={...data,start:start.value,end:end.value,kind:kind.value}
    }
    const body=JSON.stringify(data)
    if(last.value!==tool+body){last.value=tool+body;key.value=crypto.randomUUID()}
    await api(tool==='create_tasks'?'/v1/create_tasks':prefix+tool,{method:'POST',body,headers:{'Idempotency-Key':key.value}})
    if(tool==='create_tasks') emit('changed')
    if(tool!=='link_memo_to_task')edit()
    message.value='已保存'
    await load()
    if(!['create_tasks','capture'].includes(tool)){await search();await related()}
  }catch(e){message.value=String(e)}
  finally{pending.value=false}
}
</script>
<template>
<section class="connections notes">
<h1>学习笔记</h1>
<section class="panel">
<h2>Memos</h2><p>{{connection}}</p>
<select v-model="category" @change="search()"><option value="">全部学科</option><option v-for="(v,k) in {'306':'西综','201':'英语一','101':'政治',Review:'复盘',Inbox:'收件箱',Favorite:'收藏',Thoughts:'学习心得'}" :key="k" :value="k">{{v}}</option></select>
<input v-model="q" placeholder="搜索 GoPost 笔记" @keyup.enter="search()"/>
<button class="button secondary" @click="search()">查询</button>
<button v-for="n in notes" :key="n.name" class="text-button" @click="open(n.name)">{{n.content.slice(0,65)}} · {{n.updateTime}}</button>
<button v-if="next" class="text-button" @click="search(next)">下一页</button>
</section>
<section class="panel">
<h2>{{selected?'编辑笔记':'快速记录'}}</h2>
<button class="text-button" @click="edit()">新建</button>
<button class="text-button" @click="preview=!preview">{{preview?'编辑':'预览'}}</button>
<div v-if="preview" class="preview" v-html="rendered"></div>
<textarea v-else rows="8" v-model="text" placeholder="输入 Markdown、链接或待办" maxlength="50000"/>
<p v-if="message" role="status">{{message}}</p>
<button class="button primary" :disabled="pending||!text.trim()" @click="save(selected?'update_memo':'create_memo')">{{selected?'更新笔记':'保存到 Memos'}}</button>
<button class="button secondary" :disabled="pending||!text.trim()" @click="save('capture')">存入收件箱</button>
<select v-model="subject"><option value="306">西综</option><option value="201">英语一</option><option value="101">政治</option></select>
<button class="text-button" :disabled="pending||!text.trim()" @click="save('create_tasks')">转为任务</button>
<select v-model="task" @change="related"><option value="">选择关联任务</option><option v-for="t in props.tasks" :key="t.id" :value="t.id">{{t.title}} · {{t.scheduled_for}}</option></select>
<button v-if="selected&&task" class="text-button" @click="save('link_memo_to_task',{name:selected.name,task_id:task})">关联当前笔记</button>
<div v-for="link in links" :key="link"><button class="text-button" @click="open(link)">{{link}}</button><button class="text-button" @click="save('link_memo_to_task',{task_id:task,name:link,unlink:true})">解除关联</button></div>
</section>
<section class="panel"><h2>收件箱</h2><p v-if="!inbox.length">暂无记录</p>
<div class="grant" v-for="i in inbox" :key="i.id"><button class="text-button" @click="edit(i.body,null,i.id)">{{i.body.slice(0,100)}}</button>{{i.task_id?'已转任务':''}} {{i.memo?'已转笔记':''}}</div>
</section>
<section class="panel"><h2>报告归档</h2>
<select v-model="kind"><option v-for="k in ['每日学习记录','每周学习小结','每月学习复盘','阶段性学习总结','模拟考试分析']" :key="k">{{k}}</option></select>
<input type="date" v-model="start"/><input type="date" v-model="end"/>
<button class="button secondary" :disabled="!text.trim()||pending" @click="save('archive_report')">按所选日期归档统计与当前正文</button>
<button v-for="r in reports" :key="r.memo" class="text-button" @click="open(r.memo)">{{r.kind}} · {{r.stamp.slice(0,10)}}</button>
</section>
</section>
</template>
<style>
.notes textarea,.preview{width:100%;overflow:auto;min-height:180px}
.notes :is(select,input,textarea){min-width:0;max-width:100%}
.notes .panel{min-width:0}
.notes .text-button{white-space:normal;overflow-wrap:anywhere;max-width:100%}
</style>
