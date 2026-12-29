<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import uPlot from 'uplot'

const props=defineProps<{
  time:number[]; primary:number[]; secondary?:number[]; third?:number[]; baseline?:number[]
  start?:number; end?:number
}>()
const emit = defineEmits<{cursor:[idx:number|undefined]}>()
const host=ref<HTMLDivElement>()
let chart:uPlot|undefined
let observer:ResizeObserver
let frame = 0
function draw() {
  const empty=props.time.map(() => null)
  chart?.setData([props.time,props.primary,props.secondary||empty,props.third||empty,props.baseline||empty])
  emit('cursor',undefined)
}
function shade(plot:uPlot) {
  if (props.start==null || props.end==null) return
  const {left,width,top,height} = plot.bbox
  const from = Math.max(left,plot.valToPos(props.start,'x',true))
  const to = Math.min(left+width,plot.valToPos(props.end,'x',true))
  if (to<=from) return
  plot.ctx.save()
  plot.ctx.fillStyle = 'rgba(255,187,88,.085)'
  plot.ctx.fillRect(from,top,to-from,height)
  plot.ctx.restore()
}
onMounted(() => {
  const el = host.value!
  const axis = { stroke:'#a5b6cf', font:'12px Segoe UI, sans-serif', gap:8,
    grid:{stroke:'#293d54'}, ticks:{show:false} }
  const line = {pxAlign:0, points:{show:false}}
  chart = new uPlot({
    width:el.clientWidth, height:el.clientHeight, padding:[18,22,0,0],
    cursor:{drag:{x:true,y:false,dist:6}, y:false, points:{size:8,width:2,fill:'#122239'}},
    legend:{show:false}, scales:{x:{time:false}},
    axes:[{...axis,size:32,space:48},{...axis,size:55,space:35}],
    series:[{},
      {...line,stroke:'#41def1',width:2.4,fill:u => {
        const {top,height}=u.bbox
        const g=u.ctx.createLinearGradient(0,top,0,top+height)
        g.addColorStop(0,'rgba(52,210,240,.20)')
        g.addColorStop(1,'rgba(52,210,240,.01)')
        return g
      }},
      {...line,stroke:'#ffbf69',width:1.6,dash:[7,5]},
      {...line,stroke:'#8de1ac',width:1.6},
      {...line,stroke:'#b8a1ff',width:1.8},
    ],
    hooks:{drawClear:[shade],setCursor:[u => {
      emit('cursor',u.cursor.idx ?? undefined)
    }]}
  },[[],[],[],[],[]],el)
  observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame)
    if (el.clientWidth && el.clientHeight)
      frame=requestAnimationFrame(() => chart?.setSize({width:el.clientWidth,height:el.clientHeight}))
  })
  observer.observe(el)
  draw()
})
watch(() => [props.time,props.primary,props.secondary,props.third,props.baseline,props.start,props.end],draw)
onUnmounted(() => { observer.disconnect(); cancelAnimationFrame(frame); chart?.destroy() })
</script>

<template>
  <div class="chart-shell"><div ref="host" class="chart"></div></div>
</template>
