<script setup lang="ts">
import type { Task } from './types'
import { states, subjectLabels } from './types'
defineProps<{ task: Task; busy?: boolean }>()
defineEmits<{ edit: [Task]; toggle: [Task] }>()
</script>
<template>
  <article class="task-card">
    <button class="check" :class="{ checked: task.status === 'done' }" :aria-label="task.status === 'done' ? '撤销完成' : '完成任务'" :disabled="busy" @click="$emit('toggle', task)">{{ task.status === 'done' ? '✓' : '' }}</button>
    <button class="task-detail" @click="$emit('edit', task)">
      <strong :class="{ completed: task.status === 'done' }">{{ task.title }}</strong>
      <span class="task-meta"><span class="subject-dot" :class="'s' + task.subject_code"></span>{{ subjectLabels[task.subject_code] }} · {{ states.find(state => state.key === task.status)?.label }} · {{ task.estimated_minutes }} 分钟 · {{ task.scheduled_for }}</span>
      <span v-if="task.target" class="task-meta">{{task.actual}} / {{task.target}} {{task.unit}} · {{Math.round(task.actual/task.target*100)}}%</span>
      <progress v-if="task.target" :max="task.target" :value="task.actual" style="max-width:100%;height:6px;accent-color:var(--accent)"/>
      <span v-if="task.fixed||task.rule_id||task.needs_review" class="task-meta">{{task.fixed?'固定':'循环'}} {{task.needs_review?'待调整':''}}</span>
    </button>
    <span class="priority" :class="task.priority">{{ task.priority }}</span>
  </article>
</template>
