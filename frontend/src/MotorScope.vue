<script setup lang="ts">
import { computed, ref } from 'vue'
import ChartCanvas from './ChartCanvas.vue'
import Icon from './Icon.vue'
import type { MotorRun } from './motor'

const props = defineProps<{ run:MotorRun, base?:MotorRun, expanded:boolean }>()
defineEmits<{ expand:[] }>()
const channels = [
  {name:'位置', unit:'°', primary:'position_deg', label:'转子位置', secondary:'目标位置'},
  {name:'转速', unit:'rpm', primary:'rpm', label:'机械转速', secondary:''},
  {name:'电流', unit:'A', primary:'iq_a', label:'Iq', secondary:'Id'},
  {name:'转矩', unit:'N·m', primary:'torque_nm', label:'电磁转矩', secondary:'外部负载'},
] as const
const channel = ref(0)
const ch = computed(() => channels[channel.value])
const time = Array.from({length:3001}, (_,i) => i / 3)
const index = ref<number>()
const secondary = computed(() => {
  const p = props.run.parameters
  switch(ch.value.primary) {
    case 'position_deg': return time.map(() => p.target_deg)
    case 'torque_nm': return time.map(t => t>=400 && t<600 ? -p.load_nm : 0)
    case 'iq_a': return props.run.id_a
    default: return undefined
  }
})
</script>

<template>
  <section class="scope motor-scope" :class="{expanded}">
    <div class="row scope-top">
      <h2><Icon name="scope"/>电机波形</h2>
      <div class="tools">
        <div class="segments">
          <button v-for="(c,i) in channels" :key="c.name" :aria-pressed="channel===i" @click="channel=i">{{c.name}}</button>
        </div>
        <button class="icon-btn" :aria-label="expanded?'退出放大':'放大波形'" @click="$emit('expand')">
          <Icon :name="expanded?'close':'expand'"/>
        </button>
      </div>
    </div>
    <div class="legend">
      <span>{{ch.label}} ({{ch.unit}})</span>
      <span v-if="secondary">{{ch.secondary}}</span>
      <span v-if="base" class="reference">基线 · {{ch.label}}</span>
    </div>
    <ChartCanvas :time="time" :primary="run[ch.primary]" :secondary="secondary" :baseline="base?.[ch.primary]"
      :start="run.parameters.load_nm?400:undefined" :end="600" @cursor="index=$event"/>
    <div class="scope-foot">
      <span>{{run.parameters.load_nm?'加载 400 – 600 ms':'空载运行'}}</span><span>时间 (ms)</span>
    </div>
    <div class="readout">
      <template v-if="index!=null">
        <b>{{time[index].toFixed(2)}} ms</b>
        <strong>{{ch.label}} {{run[ch.primary][index].toFixed(3)}} {{ch.unit}}</strong>
        <span v-if="secondary">{{ch.secondary}} {{secondary[index].toFixed(3)}} {{ch.unit}}</span>
        <span v-if="channel===0">反馈 {{run.encoder_deg[index].toFixed(3)}}°</span>
        <span v-if="base" class="purple">基线 {{base[ch.primary][index].toFixed(3)}} {{ch.unit}}</span>
      </template>
      <template v-else><b>30 kHz</b>悬停读数 · 拖选放大 · 双击复位</template>
    </div>
  </section>
</template>

<style scoped>
.legend .reference:before{border-top:2px solid #b8a1ff}
.readout{margin-top:14px;border-top:1px solid #ffffff18;display:flex;gap:6px 16px;flex-wrap:wrap;font-size:12px;padding-top:13px;color:#b4c8df}
.readout strong{color:#41def1}
.readout b{color:white}
.readout .purple{color:#b8a1ff}
@media(max-width:400px){.motor-scope h2{font-size:13px}.segments button{min-width:32px}}
</style>
