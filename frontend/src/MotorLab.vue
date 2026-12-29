<script setup lang="ts">
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref, shallowRef, watch } from 'vue'
import Icon from './Icon.vue'
import MotorScope from './MotorScope.vue'
import { request } from './lab'
import { presets, fields, measures, csvUrl, describeMotor, type MotorRun, type MotorSummary } from './motor'

const emit = defineEmits<{ notice:[message:string] }>()
const plan = reactive({...presets[1].plan})
const run = shallowRef<MotorRun>()
const base = shallowRef<MotorRun>()
const records = shallowRef<MotorSummary[]>([])
const expanded = ref(false)
const busy = ref(false)
const pending = ref(false)
const saved = ref(false)
const error = ref('')
const historyError = ref(false)
const tuning = ref<HTMLDialogElement>()
const maxIq = ref(4)
const maxOvershoot = ref(10)
const search = shallowRef<{count:number; failed:number; accepted:MotorSummary[]}>()
const searchError = ref('')
async function tune() {
  if (!ready.value) return
  busy.value=true
  search.value=undefined
  searchError.value=''
  try {
    search.value=await request<typeof search.value>('motor/search?max_iq='+maxIq.value+'&max_overshoot='+maxOvershoot.value,plan)
  } catch(e) {
    searchError.value=e instanceof Error? e.message : '试算失败'
  } finally { busy.value=false }
}
function apply(candidate:MotorSummary) {
  base.value=run.value
  Object.assign(plan,candidate.parameters)
  tuning.value?.close()
  emit('notice','已应用试算参数，原曲线已设为基线')
}
let timer = 0
let preview:AbortController|undefined
const valid = computed(() => fields.every(({key,min,max}) =>
  Number.isFinite(plan[key]) && plan[key]>=min && plan[key]<=max))
const ready = computed(() => valid.value && !!run.value && !busy.value && !pending.value)
const preset = computed(() => presets.find(p => fields.every(({key}) => plan[key]===p.plan[key])))
function failure(e:unknown) {
  error.value = e instanceof Error && !(e instanceof TypeError) ? e.message : '连接失败，请重新打开实验台'
}
function stop() {
  preview?.abort()
  clearTimeout(timer)
  pending.value=false
}
function adjust() {
  stop()
  saved.value=false
  error.value=''
  if (!valid.value) {
    run.value=undefined
    return
  }
  pending.value=true
  const controller=new AbortController()
  preview=controller
  timer=window.setTimeout(async () => {
    try {
      const next=await request<MotorRun>('motor/preview',plan,controller.signal)
      if (!controller.signal.aborted) run.value=next
    } catch(e) {
      if (!controller.signal.aborted) {run.value=undefined; failure(e)}
    } finally {
      if (!controller.signal.aborted) pending.value=false
    }
  },150)
}
watch(plan,() => {if(!busy.value) adjust()},{flush:'sync'})
async function loadHistory() {
  try {
    records.value=await request<MotorSummary[]>('motor/runs')
    historyError.value=false
  } catch { historyError.value=true }
}
async function execute(id?:string, compare=false) {
  if (busy.value || (!id && !valid.value)) return
  stop()
  busy.value=true
  error.value=''
  try {
    const result = id ? await request<MotorRun>('motor/runs/'+id) : await request<MotorRun>('motor/runs',plan)
    if (compare) base.value=result
    else {
      Object.assign(plan,result.parameters)
      run.value=result
      saved.value=true
      if (!id) await loadHistory()
    }
    if(id) window.scrollTo({top:0,behavior:'smooth'})
    emit('notice',compare?'已叠加历史基线':id?'已载入电机实验':'已保存全部 30,001 个采样点')
  } catch(e) {failure(e)}
  finally {busy.value=false}
}
function escape(e:KeyboardEvent) {if(e.key==='Escape') expanded.value=false}
onMounted(adjust)
onActivated(() => { loadHistory(); window.addEventListener('keydown',escape) })
onDeactivated(() => {expanded.value=false; window.removeEventListener('keydown',escape)})
onUnmounted(stop)
</script>

<template>
  <main class="wrap motor">
    <div class="row title">
      <div><h1>伺服电机仿真</h1><p>moteus 位置控制 · MJ5208 模型 · 24 V · 30 kHz</p></div>
      <div class="tools">
        <button class="sub" :disabled="!ready && !base" @click="base=base?undefined:run">
          <Icon :name="base?'close':'compare'"/>{{base?'取消对比':'设为基线'}}
        </button>
        <a class="sub download" v-if="saved && run" :href="csvUrl(run.id)"><Icon name="export"/>导出 CSV</a>
        <button class="tune" @click="search=undefined;searchError='';tuning?.showModal()" :disabled="!ready"><Icon name="tune"/>增益试算</button>
      </div>
    </div>
    <div v-if="error" role="alert">{{error}}</div>
    <div v-if="base" class="compare row">
      <span>基线　{{describeMotor(base.parameters)}}</span>
      <button @click="base=undefined">移除</button>
    </div>
    <div class="layout">
      <div v-if="expanded" class="shade" @click="expanded=false"></div>
      <MotorScope v-if="run" :run="run" :base="base" :expanded="expanded" @expand="expanded=!expanded"/>
      <div v-else class="scope placeholder">{{!valid?'请检查参数范围':pending?'正在仿真…':'暂无波形'}}</div>
      <form class="panel editor" @submit.prevent="ready && execute()">
        <div class="row">
          <h2><Icon name="settings"/>工况与参数</h2>
          <button type="button" class="link" :disabled="busy" @click="Object.assign(plan,presets[1].plan);adjust()"><Icon name="reset"/>重置</button>
        </div>
        <fieldset :disabled="busy">
          <div class="presets">
            <button type="button" v-for="p in presets" :key="p.name" :aria-pressed="preset===p"
              @click="Object.assign(plan,p.plan)">{{p.name}}</button>
          </div>
          <div class="control" v-for="f in fields" :key="f.key">
            <div class="row">
              <label :for="'motor-'+f.key">{{f.label}}</label>
              <div class="value">
                <input :id="'motor-'+f.key" type="number" :min="f.min" :max="f.max" step="any" required
                  v-model.number="plan[f.key]"><span>{{f.unit}}</span>
              </div>
            </div>
            <input type="range" v-model.number="plan[f.key]" :aria-label="f.label+'滑块'"
              :min="f.min" :max="f.max" :step="f.step" :style="{'--progress':(plan[f.key]-f.min)/(f.max-f.min)*100+'%'}">
          </div>
        </fieldset>
        <button class="primary" :disabled="!valid || busy || pending" @click="!run && adjust()"><Icon name="play"/>{{busy?'处理中…':pending?'正在预览…':run?'运行并保存':'重试预览'}}</button>
      </form>
    </div>
    <div class="metrics">
      <section v-for="m in measures" :key="m.key" class="panel metric">
        <i><Icon :name="m.icon"/></i>
        <div><span>{{m.label}}</span>
          <strong>{{run?.metrics[m.key].toFixed(m.digits) ?? '—'}} <small>{{m.unit}}</small></strong>
          <p v-if="base">基线 {{base.metrics[m.key].toFixed(m.digits)}} {{m.unit}}</p>
        </div>
      </section>
    </div>
    <section class="panel records">
      <div class="row"><h2><Icon name="history"/>电机实验记录</h2>
        <button class="link" @click="loadHistory"><Icon name="reset"/>刷新</button>
      </div>
      <div v-if="historyError" class="empty">加载失败，请刷新记录。</div>
      <div v-else-if="!records.length" class="empty">保存实验后可在这里回放、对比或导出完整 CSV。</div>
      <div v-else class="table">
        <table>
          <thead><tr><th>实验时间</th><th>目标</th><th>Kp / Kd</th><th>惯量</th><th>负载</th><th>峰值 Iq</th><th>窗口偏差</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="item in records" :key="item.id" :class="{current:saved && item.id===run?.id}">
              <td>{{new Date(item.created_utc).toLocaleString('zh-CN',{hour12:false})}}</td>
              <td>{{item.parameters.target_deg}}°</td>
              <td>{{item.parameters.kp}} / {{item.parameters.kd}}</td>
              <td>{{item.parameters.inertia}}×</td><td>{{item.parameters.load_nm}} N·m</td>
              <td>{{item.metrics.peak_iq.toFixed(2)}} A</td><td>{{item.metrics.deviation_deg.toFixed(2)}}°</td>
              <td><button :disabled="busy || pending" @click="execute(item.id)">回放</button>
                <button :disabled="!ready" @click="execute(item.id,true)">对比</button>
                <a :href="csvUrl(item.id)">CSV</a></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <dialog ref="tuning" @cancel="busy && $event.preventDefault()">
      <div class="row">
        <h2>位置环增益试算</h2>
        <button class="icon-btn" :disabled="busy" aria-label="关闭试算" @click="tuning?.close()"><Icon name="close"/></button>
      </div>
      <p>固定目标、惯量和负载，在当前 Kp、Kd 附近试算最多 9 组。要求最后 100 ms 位置误差保持在目标的 ±2% 内，按全程平均绝对误差从小到大排列。</p>
      <form @submit.prevent="tune">
        <fieldset :disabled="busy" @input="search=undefined">
          <label class="row">初始超调上限 (%)<input class="value" type="number" min="0" max="100" step="any" v-model.number="maxOvershoot" required></label>
          <label class="row">峰值 Iq 上限 (A)<input class="value" type="number" min="0.001" max="100" step="any" v-model.number="maxIq" required></label>
        </fieldset>
        <button class="primary" :disabled="busy">{{busy?'正在逐组仿真…':'开始试算'}}</button>
      </form>
      <div v-if="searchError" role="alert">{{searchError}}</div>
      <template v-if="search">
        <p>{{search.count}} 组中有 {{search.accepted.length}} 组达标，{{search.failed}} 组退出位置模式。{{search.accepted.length?'应用后可对比原波形。':'请调整上限或初始参数。'}}</p>
        <div class="table" v-if="search.accepted.length">
          <table>
            <thead><tr><th>Kp / Kd</th><th>初始超调</th><th>峰值 Iq</th><th>平均误差</th><th></th></tr></thead>
            <tbody><tr v-for="item in search.accepted" :key="item.id">
              <td>{{+item.parameters.kp.toPrecision(6)}} / {{+item.parameters.kd.toPrecision(6)}}</td>
              <td>{{item.metrics.overshoot_pct.toFixed(2)}}%</td>
              <td>{{item.metrics.peak_iq.toFixed(2)}} A</td>
              <td>{{item.metrics.mae_deg.toFixed(3)}}°</td>
              <td><button :disabled="item.parameters.kp===plan.kp && item.parameters.kd===plan.kd" @click="apply(item)">{{item.parameters.kp===plan.kp && item.parameters.kd===plan.kd?'当前':'应用'}}</button></td>
            </tr></tbody>
          </table>
        </div>
      </template>
    </dialog>
  </main>
</template>

<style scoped>
.editor{padding:21px 23px}
.tools .tune{height:40px;font-size:13px;padding:0 15px}
dialog{width:min(585px,95vw);max-height:88vh}
dialog label{margin-top:8px}
dialog td,dialog th{padding:10px 7px}
dialog td button{margin:0}
@media(max-width:470px){.title .tools{gap:6px;flex-wrap:wrap}.title .tools>*{padding:0 8px;gap:4px}}
.presets{display:grid;grid-template-columns:repeat(3,1fr);padding:4px;border-radius:10px;margin:16px 0 0;background:#eff3fa}
.presets button{color:#65748c;height:31px;border-radius:7px;font-size:13px}
.presets button[aria-pressed=true]{color:var(--blue);background:white;box-shadow:0 2px 6px #183c7514}
.control{margin-top:14px}
.value{width:108px;padding:4px 9px}
.value input:invalid{color:#c23e27}
input[type=range]{margin:11px 0 7px}
.primary{margin-top:17px}
[role=alert]{margin-bottom:12px}
.download{display:flex;align-items:center;justify-content:center;font-weight:550;gap:8px;color:inherit}
@media(max-width:680px){.metric{padding:12px}.metric strong{font-size:21px}}
</style>
