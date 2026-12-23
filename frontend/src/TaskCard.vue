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
    </button>
    <span class="priority" :class="task.priority">{{ task.priority }}</span>
  </article>
</template>
