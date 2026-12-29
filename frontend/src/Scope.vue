<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import uPlot from 'uplot'
import Icon from './Icon.vue'
import type { Run } from './lab'

const props = defineProps<{ run?: Run; base?: Run; expanded: boolean }>()
defineEmits<{ expand: [] }>()
const host = ref<HTMLDivElement>()
const windowMs = ref(500)
const cursor = ref<{x:number; y:number; idx:number}>()
const peak = ref<{x:number; y:number; value:number}>()
let chart: uPlot | undefined
let observer: ResizeObserver
let frame = 0

function redraw() {
  const run = props.run
  if (!chart || !run) return
  const n = windowMs.value + 1
  const baseline = props.base?.position_deg.slice(0, n) || Array(n).fill(null)
  chart.setData([run.time_ms.slice(0, n), run.position_deg.slice(0, n),
    baseline, Array(n).fill(run.parameters.target_deg)])
  cursor.value = undefined
}

function markPeak(plot: uPlot) {
  const y = plot.data[1] as number[]
  peak.value = undefined
  if (!props.run || !y?.length) return
  const value = Math.max(...y)
  const idx = y.indexOf(value)
  if (value <= props.run.parameters.target_deg * 1.001 || idx === y.length - 1) return
  peak.value = {x: plot.valToPos(idx,'x') + plot.over.offsetLeft,
    y: plot.valToPos(value,'y') + plot.over.offsetTop, value}
}

onMounted(() => {
  const el = host.value!
  const axis = {
    stroke: '#a5b6cf', font: '12px Segoe UI, sans-serif', gap: 10,
    grid: { stroke: '#283b53', width: 1 },
    ticks: { show: false },
  }
  chart = new uPlot({
    width: el.clientWidth, height: el.clientHeight, padding: [30,22,0,0],
    legend: {show:false},
    cursor: {drag:{x:false,y:false},y:false,points:{size:8,width:2,fill:'#122239'}},
    scales: { x:{time:false}, y:{range: (_, min, max) => [Math.min(0,min),max * 1.22]} },
    axes: [
      {...axis, size:34, space:45},
      {...axis, size:44, space:36, values: (_, vals) => vals.map(v => Number(v.toFixed(2)) + '°')},
    ],
    series: [
      {},
      {stroke:'#41def1',width:2.6,pxAlign:0,points:{show:false},fill: plot => {
        const {top,height} = plot.bbox
        const gradient = plot.ctx.createLinearGradient(0,top,0,top+height)
        gradient.addColorStop(0,'rgba(52,210,240,.26)')
        gradient.addColorStop(1,'rgba(52,210,240,.01)')
        return gradient
      }},
      {stroke:'#b8a1ff',width:2,pxAlign:0,points:{show:false}},
      {stroke:'#ffbf69',dash:[7,6],width:1.6,points:{show:false}},
    ],
    hooks: {
      draw: [markPeak],
      setCursor: [plot => {
        const {idx, left, top} = plot.cursor
        if (idx == null || left == null || left < 0 || top == null || top < 0) {
          cursor.value = undefined
          return
        }
        const x = left + plot.over.offsetLeft
        cursor.value = {x: x > el.clientWidth - 166 ? x-156 : x+12, y: Math.max(0, Math.min(el.clientHeight-134, top)),idx}
      }],
    },
  }, [[],[],[],[]], el)
  observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(() => chart?.setSize({width:el.clientWidth,height:el.clientHeight}))
  })
  observer.observe(el)
  redraw()
})
watch([() => props.run, () => props.base, windowMs], redraw)
onUnmounted(() => { observer.disconnect(); cancelAnimationFrame(frame); chart?.destroy() })
</script>

<template>
  <section class="scope" :class="{expanded}">
    <div class="row scope-top">
      <h2><Icon name="scope"/>响应波形</h2>
      <div class="tools">
        <div class="segments">
          <button v-for="ms in [250,500,1000]" :key="ms" :aria-pressed="ms===windowMs"
            @click="windowMs=ms">{{ ms === 1000 ? '1 s' : ms+' ms' }}</button>
        </div>
        <button class="icon-btn" :aria-label="expanded?'退出放大':'放大波形'" @click="$emit('expand')">
          <Icon :name="expanded?'close':'expand'"/>
        </button>
      </div>
    </div>
    <div class="legend">
      <span>位置响应</span><span>目标位置 {{run?.parameters.target_deg}}°</span><span v-if="base">基线响应</span>
    </div>
    <div class="chart-shell">
      <div ref="host" class="chart"></div>
      <div v-if="cursor && run" class="tooltip" :style="{left:cursor.x+'px',top:cursor.y+'px'}">
        <b>{{cursor.idx}} ms</b><br>响应 {{run.position_deg[cursor.idx]?.toFixed(3)}}°<br>
        目标 {{run.parameters.target_deg}}°
        <template v-if="base"><br>基线 {{base.position_deg[cursor.idx]?.toFixed(3)}}°</template>
      </div>
      <div v-else-if="peak" class="peak"
        :style="{left:peak.x+'px',top:peak.y+'px'}">
        <span>{{peak.value.toFixed(2)}}°</span>
      </div>
    </div>
    <div class="scope-foot"><span>采样率 1 kHz</span><span>时间 (ms)</span></div>
  </section>
</template>
