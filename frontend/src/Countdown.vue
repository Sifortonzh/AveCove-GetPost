<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
const props = defineProps<{ target: string }>()
const timestamp = ref(Date.now())
let timer: number
onMounted(() => { timer = window.setInterval(() => { timestamp.value = Date.now() }, 250) })
onUnmounted(() => window.clearInterval(timer))
const parts = computed(() => {
  const seconds = Math.max(0, Math.floor((Date.parse(props.target) - timestamp.value) / 1000))
  return [
    { value: Math.floor(seconds / 86400), unit: '天', tone: 'coral' },
    { value: Math.floor(seconds / 3600) % 24, unit: '时', tone: 'mint' },
    { value: Math.floor(seconds / 60) % 60, unit: '分', tone: 'blue' },
    { value: seconds % 60, unit: '秒', tone: 'gold' }
  ]
})
</script>
<template>
  <section class="countdown" aria-label="考研倒计时">
    <h1>距离打一场漂亮仗还有：</h1>
    <div class="clock">
      <div v-for="part in parts" :key="part.unit" class="clock-part" :class="part.tone">
        <span class="clock-number">{{ String(part.value).padStart(part.unit === '天' ? 1 : 2, '0') }}</span><span class="clock-unit">{{ part.unit }}</span>
      </div>
    </div>
  </section>
</template>
