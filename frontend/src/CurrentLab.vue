<script setup lang="ts">
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref, shallowRef, watch } from 'vue'
import Icon from './Icon.vue'
import CurrentScope from './CurrentScope.vue'
import { request } from './lab'
import { initial, csv, describe, rotorName, measures, exportSweep, type Run, type Summary, type Scan } from './current'

const emit=defineEmits<{notice:[message:string]}>()
const plan=reactive({...initial})
const run=shallowRef<Run>()
const base=shallowRef<Run>()
const records=shallowRef<Summary[]>([])
const scan=shallowRef<Scan[]>([])
const dialog=ref<HTMLDialogElement>()
const expanded=ref(false)
const busy=ref(false)
const pending=ref(false)
const saved=ref(false)
const error=ref('')
const historyError=ref(false)
const valid=computed(() => Number.isFinite(plan.target_a) && Math.abs(plan.target_a)>=0.5 && Math.abs(plan.target_a)<=10
  && Number.isInteger(plan.bandwidth_hz) && plan.bandwidth_hz>=100 && plan.bandwidth_hz<=1500)
const ready=computed(() => valid.value && !!run.value && !busy.value && !pending.value)
let timer=0
let controller:AbortController|undefined

function fail(e:unknown) {
  error.value=e instanceof Error && !(e instanceof TypeError)?e.message:'本地服务无法连接，请重新打开实验台'
}
function stop() {
  clearTimeout(timer)
  controller?.abort()
  pending.value=false
}
function adjust() {
  stop()
  saved.value=false
  error.value=''
  if(!valid.value) { run.value=undefined;return }
  const next=new AbortController()
  controller=next
  pending.value=true
  timer=window.setTimeout(async()=>{
    try{
      const data=await request<Run>('current/preview',plan,next.signal)
      if (!next.signal.aborted) run.value=data
    }catch(e){
      if (!next.signal.aborted){run.value=undefined;fail(e)}
    }finally{
      if (!next.signal.aborted) pending.value=false
    }
  },140)
}
watch(plan,()=>{if(!busy.value)adjust()},{flush:'sync'})
async function loadHistory(){
  try{
    records.value=await request<Summary[]>('current/runs')
    historyError.value=false
  }catch{historyError.value=true}
}
async function task(action:()=>Promise<void>){
  if(busy.value || pending.value)return
  busy.value=true
  error.value=''
  try{await action()}catch(e){fail(e)}finally{busy.value=false}
}
function execute(id?:string,compare=false){
  if(!id&&!ready.value)return
  task(async()=>{
    const data=id?await request<Run>('current/runs/'+id):await request<Run>('current/runs',plan)
    if(compare)base.value=data
    else{
      Object.assign(plan,data.parameters)
      run.value=data
      saved.value=true
      if(!id)await loadHistory()
    }
    if(id)window.scrollTo({top:0,behavior:'smooth'})
    emit('notice',compare?'已叠加同名通道':id?'已载入电流环实验':'已保存 601 个采样点')
  })
}
function sweep(){
  if(!ready.value)return
  scan.value=[]
  dialog.value?.showModal()
  task(async()=>{scan.value=await request<Scan[]>('current/sweep',plan)})
}
function overlay(hz:number){
  base.value=run.value
  plan.bandwidth_hz=hz
  dialog.value?.close()
}
function escape(e:KeyboardEvent){if(e.key==='Escape')expanded.value=false}
onMounted(adjust)
onActivated(()=>{loadHistory();window.addEventListener('keydown',escape)})
onDeactivated(()=>{expanded.value=false;window.removeEventListener('keydown',escape)})
onUnmounted(stop)
</script>

<template>
  <main class="wrap current">
    <div class="row title">
      <div><h1>FOC 电流环实验</h1><p>MJ5208 模型 · 24 V · 30 kHz · 20 ms 采样窗口</p></div>
      <div class="tools">
        <button class="sub" :disabled="!ready && !base" @click="base=base?undefined:run">
          <Icon :name="base?'close':'compare'"/>{{base?'取消对比':'设为基线'}}
        </button>
        <a class="sub" v-if="saved && run" :href="csv(run.id)"><Icon name="export"/>导出 CSV</a>
        <button class="tune" :disabled="!ready" @click="sweep"><Icon name="tune"/>带宽扫描</button>
      </div>
    </div>
    <div v-if="error && !dialog?.open" role="alert">{{error}}</div>
    <div class="row compare" v-if="base">
      <span>基线　{{describe(base.parameters)}}{{base.parameters.axis!==plan.axis?' · 叠加同名通道':''}}</span>
      <button @click="base=undefined">移除</button>
    </div>
    <div class="layout">
      <div v-if="expanded" class="shade" @click="expanded=false"></div>
      <CurrentScope v-if="run" :run="run" :base="base" :expanded="expanded" @expand="expanded=!expanded"/>
      <div v-else class="scope placeholder">{{!valid?'请检查电流幅值和带宽范围':pending?'正在仿真…':'暂无波形'}}</div>
      <form class="panel editor" @submit.prevent="execute()">
        <div class="row"><h2><Icon name="settings"/>电流指令</h2>
          <button class="link" type="button" :disabled="busy" @click="Object.assign(plan,initial);adjust()"><Icon name="reset"/>重置</button>
        </div>
        <fieldset :disabled="busy">
          <div class="pick">
            <button type="button" :aria-pressed="plan.axis==='q'" @click="plan.axis='q'">Iq · 交轴</button>
            <button type="button" :aria-pressed="plan.axis==='d'" @click="plan.axis='d'">Id · 直轴</button>
          </div>
          <div class="control">
            <div class="row"><label for="target-a">阶跃电流</label>
              <div class="value"><input id="target-a" type="number" min="-10" max="10" step="any" required v-model.number="plan.target_a"><span>A</span></div>
            </div>
            <input type="range" aria-label="阶跃电流滑块" min="-10" max="10" step="0.5" v-model.number="plan.target_a"
              :style="{'--progress':(plan.target_a+10)*5+'%'}">
            <div class="row ends"><span>−10 A</span><span :class="{invalid:Math.abs(plan.target_a)<0.5}">幅值 ≥ 0.5 A</span><span>10 A</span></div>
          </div>
          <div class="control">
            <div class="row"><label for="bandwidth">配置带宽</label>
              <div class="value"><input id="bandwidth" type="number" min="100" max="1500" step="1" required v-model.number="plan.bandwidth_hz"><span>Hz</span></div>
            </div>
            <input type="range" aria-label="配置带宽滑块" min="100" max="1500" step="10" v-model.number="plan.bandwidth_hz"
              :style="{'--progress':(plan.bandwidth_hz-100)/14+'%'}">
            <div class="row ends"><span>100 Hz</span><span>1500 Hz</span></div>
          </div>
          <div class="pick">
            <button type="button" :aria-pressed="plan.rotor==='locked'" @click="plan.rotor='locked'">锁定转子</button>
            <button type="button" :aria-pressed="plan.rotor==='free'" @click="plan.rotor='free'">自由转动</button>
          </div>
          <p>2 ms 加入指令，14 ms 撤除。另一轴给定为 0 A。</p>
        </fieldset>
        <button v-if="!run && !pending" class="primary" type="button" :disabled="!valid || busy" @click="adjust">重试预览</button>
        <button v-else class="primary" :disabled="!ready"><Icon name="play"/>{{busy?'处理中…':pending?'正在预览…':'运行并保存'}}</button>
      </form>
    </div>
    <div class="metrics">
      <section v-for="m in measures" :key="m.key" class="panel metric">
        <i><Icon :name="m.icon"/></i>
        <div><span>{{m.label}}</span>
          <strong>{{run?(run.metrics[m.key]?.toFixed(m.digits)??m.empty):'—'}}
            <small v-if="run?.metrics[m.key]!=null">{{m.unit}}</small>
          </strong>
          <p v-if="base">基线 {{base.metrics[m.key]?.toFixed(m.digits)??m.empty}} {{base.metrics[m.key]!=null?m.unit:''}}</p>
        </div>
      </section>
    </div>
    <section class="panel records">
      <div class="row"><h2><Icon name="history"/>电流环记录</h2>
        <button class="link" @click="loadHistory"><Icon name="reset"/>刷新</button>
      </div>
      <div v-if="historyError" class="empty">记录读取失败，请刷新。</div>
      <div v-else-if="!records.length" class="empty">保存后可回放波形、叠加对比或导出全部 601 个采样点。</div>
      <div v-else class="table">
        <table>
          <thead><tr><th>实验时间</th><th>电流指令</th><th>转子</th><th>配置带宽</th><th>上升时间</th><th>超调量</th><th>调节时间</th><th>操作</th></tr></thead>
          <tbody><tr v-for="item in records" :key="item.id" :class="{current:saved && item.id===run?.id}">
            <td>{{new Date(item.created_utc).toLocaleString('zh-CN',{hour12:false})}}</td>
            <td>I{{item.parameters.axis}} {{item.parameters.target_a}} A</td>
            <td>{{rotorName(item.parameters.rotor)}}</td><td>{{item.parameters.bandwidth_hz}} Hz</td>
            <td>{{item.metrics.rise_ms==null?'未达到':item.metrics.rise_ms.toFixed(3)+' ms'}}</td>
            <td>{{item.metrics.overshoot_pct.toFixed(2)}}%</td>
            <td>{{item.metrics.settling_ms==null?'未稳定':item.metrics.settling_ms.toFixed(3)+' ms'}}</td>
            <td><button :disabled="busy||pending" @click="execute(item.id)">回放</button>
              <button :disabled="!ready" @click="execute(item.id,true)">对比</button><a :href="csv(item.id)">CSV</a></td>
          </tr></tbody>
        </table>
      </div>
    </section>
    <dialog ref="dialog" @cancel="busy && $event.preventDefault()">
      <div class="row">
        <h2><Icon name="scope"/>电流环带宽扫描</h2>
        <button class="icon-btn" :disabled="busy" aria-label="关闭扫描" @click="dialog?.close()"><Icon name="close"/></button>
      </div>
      <p>{{describe(plan)}}　·　{{busy?'正在逐组仿真…':'选择任一带宽，与当前设置叠加对比。'}}</p>
      <div v-if="error" role="alert">{{error}}</div>
      <template v-if="scan.length">
        <div class="table">
          <table>
            <thead><tr><th>配置带宽</th><th>上升时间</th><th>超调量</th><th>调节时间</th><th>末段误差</th><th></th></tr></thead>
            <tbody><tr v-for="row in scan" :key="row.bandwidth_hz" :class="{current:row.bandwidth_hz===plan.bandwidth_hz}">
              <td>{{row.bandwidth_hz}} Hz</td>
              <template v-if="row.metrics">
                <td v-for="m in measures" :key="m.key" :class="{invalid:row.metrics[m.key]==null}">
                  {{row.metrics[m.key]?.toFixed(m.digits)??m.empty}} {{row.metrics[m.key]!=null?m.unit:''}}
                </td>
                <td><button v-if="row.bandwidth_hz!==plan.bandwidth_hz" @click="overlay(row.bandwidth_hz)">对比</button><span v-else>当前</span></td>
              </template>
              <td v-else colspan="5" class="invalid">控制器退出电流模式</td>
            </tr></tbody>
          </table>
        </div>
        <div class="row footer"><span>±2% 误差带 · 最少保持 1 ms</span>
          <button class="sub" @click="exportSweep(scan,plan)"><Icon name="export"/>导出扫描表</button>
        </div>
      </template>
    </dialog>
  </main>
</template>

<style scoped>
.pick{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:20px;background:#eff3fa;border-radius:10px;padding:4px}
.pick button{height:33px;color:#65748c;border-radius:7px;font-size:13px}
.pick button[aria-pressed=true]{color:var(--blue);background:#fff;box-shadow:0 2px 6px #183c7514}
fieldset p{font-size:12px;margin:12px 0 15px}
a.sub{display:flex;justify-content:center;align-items:center;gap:7px;color:inherit;font-weight:550}
.tools .tune{height:40px;font-size:13px;padding:0 15px}
.invalid,input:invalid{color:#bf572d}
[role=alert]{margin-bottom:12px}
dialog{width:min(740px,95vw)}
dialog td,dialog th{padding:14px 10px}
dialog td button{margin:0}
dialog tr.current{color:var(--blue);font-weight:600}
.footer{margin-top:20px;color:var(--muted);font-size:12px}
@media(max-width:480px){.title .tools{gap:6px;flex-wrap:wrap}.title .tools>*{padding:0 8px;gap:4px}.metric{padding:13px 11px}.metric strong{font-size:21px}dialog{padding:16px}}
</style>
