<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from './Icon.vue'
import ChartCanvas from './ChartCanvas.vue'
import type { Run } from './current'
const props = defineProps<{run:Run; base?:Run; expanded:boolean}>()
defineEmits<{expand:[]}>()
const channel=ref(0)
const index=ref<number>()
const views=computed(() => {
  const q=props.run.parameters.axis==='q'
  return [
    {title:'电流',unit:'A',lines:[
      {key:q?'iq_a':'id_a',label:q?'Iq':'Id'}, {key:'ref_a',label:'给定'},
      {key:q?'id_a':'iq_a',label:q?'Id':'Iq'}]},
    {title:'电压',unit:'V',lines:[{key:'vq_v',label:'Vq 指令'},{key:'vd_v',label:'Vd 指令'}]},
    {title:'三相',unit:'A',lines:[{key:'ia_a',label:'Ia'},{key:'ib_a',label:'Ib'},{key:'ic_a',label:'Ic'}]},
    {title:'转速',unit:'rpm',lines:[{key:'rpm',label:'机械转速'}]},
    {title:'转矩',unit:'N·m',lines:[{key:'torque_nm',label:'电磁转矩'}]},
  ] as const
})
const view=computed(() => views.value[channel.value])
const lines=computed(() => view.value.lines)
const data=computed(() => lines.value.map(l=>props.run[l.key]))
</script>

<template>
  <section class="scope" :class="{expanded}">
    <div class="row scope-top">
      <h2><Icon name="scope"/>阶跃波形</h2>
      <div class="tools">
        <div class="segments">
          <button v-for="(v,i) in views" :key="v.title" :aria-pressed="channel===i" @click="channel=i">{{v.title}}</button>
        </div>
        <button class="icon-btn" :aria-label="expanded?'退出放大':'放大波形'" @click="$emit('expand')">
          <Icon :name="expanded?'close':'expand'"/>
        </button>
      </div>
    </div>
    <div class="legend">
      <span v-for="l in lines" :key="l.key">{{l.label}} ({{view.unit}})</span>
      <span v-if="base" class="reference">基线 · {{lines[0].label}}</span>
    </div>
    <ChartCanvas :time="run.time_ms" :primary="data[0]" :secondary="data[1]" :third="data[2]"
      :baseline="base?.[lines[0].key]" :start="2" :end="14" @cursor="index=$event"/>
    <div class="scope-foot"><span>指令区间 2 – 14 ms</span><span>时间 (ms)</span></div>
    <div class="readout">
      <template v-if="index!=null">
        <b>{{run.time_ms[index].toFixed(3)}} ms</b>
        <span v-for="(l,i) in lines" :key="l.key">{{l.label}} {{data[i][index].toFixed(3)}} {{view.unit}}</span>
        <em v-if="base">基线 {{base[lines[0].key][index].toFixed(3)}} {{view.unit}}</em>
      </template>
      <template v-else><b>601 点</b>悬停读数 · 拖选放大 · 双击复位</template>
    </div>
  </section>
</template>

<style scoped>
.legend span:nth-child(3):before{border-color:#8de1ac}
.legend span.reference:before{border-top:2px solid #b8a1ff}
.readout{margin-top:14px;border-top:1px solid #ffffff18;display:flex;gap:6px 16px;flex-wrap:wrap;font-size:12px;padding-top:13px;color:#b4c8df}
.readout b{color:white}
.readout span:nth-of-type(1){color:#41def1}
.readout span:nth-of-type(2){color:#ffbf69}
.readout span:nth-of-type(3){color:#8de1ac}
.readout em{font-style:normal;color:#b8a1ff}
@media(max-width:1030px){.segments button{min-width:36px}.scope-top h2 svg{display:none}}
@media(max-width:475px){.segments button{min-width:31px;padding:0 4px}.scope-top h2{font-size:13px}.legend{gap:8px}}
@media(max-width:360px){.scope-top h2{display:none}.scope-top .tools{width:100%;justify-content:space-between}}
</style>
