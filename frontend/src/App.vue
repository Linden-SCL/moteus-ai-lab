<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, shallowRef } from 'vue'
import Scope from './Scope.vue'
import MotorLab from './MotorLab.vue'
import CurrentLab from './CurrentLab.vue'
import Icon from './Icon.vue'
import { defaults, controls, request, describe, download, type Run, type Summary, type Search } from './lab'

const plan = reactive({ ...defaults })
const run = shallowRef<Run>()
const baseline = shallowRef<Run>()
const recent = ref<Summary[]>([])
const history = ref(false)
const lab = ref<'motor'|'current'|'demo'>(location.hash==='#current'?'current':'motor')
function switchLab(next:'motor'|'current'|'demo') {
  lab.value=next
  expanded.value=false
  history.value=false
  window.history.replaceState(null, '', next==='current'?'#current':location.pathname)
  window.scrollTo(0,0)
}
const expanded = ref(false)
const dialog = ref<HTMLDialogElement>()
const modal = ref<'help'|'tune'>('help')
const limit = ref(5)
const search = shallowRef<Search>()
const busy = ref(false)
const pending = ref(false)
const saved = ref(false)
const error = ref('')
const notice = ref('')
let toastTimer = 0
let pulse = 0
let preview: AbortController | undefined

const measures = [
  { key:'overshoot_pct', label:'超调量', icon:'peak', unit:'%', digits:2, empty:'—' },
  { key:'rise_ms', label:'上升时间', icon:'rise', unit:'ms', digits:0, empty:'未达到' },
  { key:'settling_ms', label:'调节时间', icon:'clock', unit:'ms', digits:0, empty:'未稳定' },
  { key:'end_error_deg', label:'末点误差', icon:'target', unit:'°', digits:4, empty:'—' },
] as const
const valid = computed(() => controls.every(({key,min,max}) =>
  Number.isFinite(plan[key]) && plan[key] >= min && plan[key] <= max))
const ready = computed(() => !busy.value && !pending.value && valid.value && !!run.value)
const visible = computed(() => history.value ? recent.value : recent.value.slice(0, 4))

function toast(message:string) {
  notice.value = message
  clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => notice.value='',2500)
}
function fail(reason:unknown) {
  error.value = reason instanceof TypeError ? '本地服务未连接，请重新打开实验台。'
    : reason instanceof Error ? reason.message : '操作失败，请重试。'
}
async function task(action:()=>Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await action() } catch (e) { fail(e) }
  finally { busy.value = false }
}
function display(next:Run, persisted:boolean) {
  run.value = next
  Object.assign(plan, next.parameters)
  saved.value = persisted
  pending.value = false
}
function cancelPreview() {
  preview?.abort()
  preview = undefined
  pending.value = false
}
async function adjust() {
  saved.value = false
  error.value = ''
  if (!valid.value) {
    cancelPreview()
    run.value = undefined
    return
  }
  if (pending.value) return
  pending.value = true
  const controller = new AbortController()
  preview = controller
  try {
    // Coalesce input events while keeping at most one preview in flight.
    while (!controller.signal.aborted) {
      await new Promise(resolve => requestAnimationFrame(resolve))
      if (controller.signal.aborted) return
      const snapshot = { ...plan }
      const next = await request<Run>('preview', snapshot, controller.signal)
      if (controller.signal.aborted) return
      run.value = next
      if (controls.every(({key}) => snapshot[key] === plan[key])) break
    }
  } catch (e) {
    if (!controller.signal.aborted) { run.value = undefined; fail(e) }
  } finally {
    if (!controller.signal.aborted) pending.value = false
  }
}
function reset() {
  Object.assign(plan, defaults)
  baseline.value = undefined
  adjust()
}
function save() {
  cancelPreview()
  task(async () => {
    const result = await request<Run>('runs/position-step',plan)
    display(result,true)
    recent.value = [result,...recent.value.slice(0,49)]
    toast('实验已保存，可在实验记录中回放')
  })
}
function showHistory(open:boolean) {
  switchLab('demo')
  history.value = open
  if (open) task(async () => { recent.value = await request<Summary[]>('runs') })
  window.scrollTo(0,0)
}
function recall(id:string, compare:boolean) {
  if (!compare) cancelPreview()
  task(async () => {
    const record = await request<Run>('runs/'+id)
    if (compare) baseline.value = record
    else { baseline.value = undefined; display(record,true) }
    showHistory(false)
    toast(compare ? '已叠加历史基线' : '已载入实验记录')
  })
}
function openModal(kind:'help'|'tune') {
  modal.value = kind
  search.value = undefined
  dialog.value?.showModal()
}
function optimize() {
  search.value = undefined
  task(async () => {
    search.value = await request<Search>('optimize?max_overshoot='+limit.value,plan)
  })
}
function apply() {
  if (!search.value?.best) return
  baseline.value = run.value
  display(search.value.best, false)
  dialog.value?.close()
  toast('已应用推荐阻尼比，原响应已设为基线')
}
function escape(e:KeyboardEvent) {
  if (e.key==='Escape') expanded.value = false
}
onMounted(() => {
  adjust()
  task(async () => { recent.value = await request<Summary[]>('runs') })
  window.addEventListener('keydown', escape)
  pulse = window.setInterval(() => fetch('/api/health').catch(fail), 30000)
})
onUnmounted(() => {
  clearInterval(pulse)
  cancelPreview()
  clearTimeout(toastTimer)
  window.removeEventListener('keydown', escape)
})
</script>

<template>
  <header>
    <div class="wrap navbar">
      <div class="brand"><img src="/lab.svg" alt="">Moteus <em>AI Lab</em></div>
      <nav>
        <button :aria-pressed="lab==='motor'" @click="switchLab('motor')"><Icon name="lab"/>电机仿真</button>
        <button :aria-pressed="lab==='current'" @click="switchLab('current')"><Icon name="scope"/>电流环</button>
        <button :aria-pressed="!history && lab==='demo'" @click="showHistory(false)"><Icon name="rise"/>二阶模型</button>
        <button :aria-pressed="history" @click="showHistory(true)"><Icon name="history"/>二阶记录</button>
      </nav>
      <div class="tools"><span class="mode">离线仿真</span>
        <button class="icon-btn" aria-label="操作指南" @click="openModal('help')"><Icon name="help"/></button>
      </div>
    </div>
  </header>
  <KeepAlive>
    <MotorLab v-if="lab==='motor'" @notice="toast"/>
    <CurrentLab v-else-if="lab==='current'" @notice="toast"/>
  </KeepAlive>
  <main v-if="lab==='demo'" class="wrap">
    <div v-if="error && !dialog?.open" role="alert">{{error}}</div>
    <div class="row title">
      <div><h1>{{history?'实验记录':'位置阶跃实验'}}</h1>
        <p>{{history?'本机最近 50 次保存的离线实验':'二阶系统仿真 · 调整参数，实时观察位置响应'}}</p>
      </div>
      <div v-if="!history" class="tools">
        <button class="sub" :disabled="!ready" @click="baseline = baseline ? undefined : run">
          <Icon :name="baseline?'close':'compare'"/>{{baseline?'取消对比':'设为基线'}}
        </button>
        <button class="sub" :disabled="!ready" @click="run && download(run)"><Icon name="export"/>导出 CSV</button>
      </div>
      <button v-else class="sub" @click="showHistory(false)">返回实验台</button>
    </div>
    <template v-if="!history">
      <div v-if="baseline" class="compare row">
        <span>基线　{{ describe(baseline.parameters) }}</span>
        <button :disabled="busy" @click="cancelPreview();display(baseline,false);baseline=undefined">恢复基线</button>
      </div>
      <div class="layout">
        <div v-if="expanded" class="shade" @click="expanded=false"></div>
        <Scope v-if="run" :run="run" :base="baseline" :expanded="expanded" @expand="expanded=!expanded"/>
        <div v-else class="scope placeholder">{{valid?'等待仿真数据…':'请将参数调整至标注范围内'}}</div>
        <form class="panel editor" @submit.prevent="save">
          <div class="row"><h2><Icon name="settings"/>模型参数</h2>
            <button type="button" class="link" @click="reset" :disabled="busy"><Icon name="reset"/>重置</button>
          </div>
          <fieldset :disabled="busy">
            <div v-for="f in controls" :key="f.key" class="control">
              <div class="row">
                <label :for="f.key">{{f.label}}</label>
                <div class="value"><input type="number" :id="f.key" v-model.number="plan[f.key]" @input="adjust"
                  :min="f.min" :max="f.max" step="any" required><span>{{f.unit}}</span></div>
              </div>
              <input type="range" :aria-label="f.label+'滑块'" v-model.number="plan[f.key]" @input="adjust"
                :min="f.min" :max="f.max" :step="f.step"
                :style="{'--progress':(plan[f.key]-f.min)/(f.max-f.min)*100+'%'}">
              <div class="row ends"><span>{{f.min}}</span><span>{{f.max}}</span></div>
            </div>
          </fieldset>
          <div class="actions">
            <button type="button" class="tune" @click="openModal('tune')" :disabled="!ready"><Icon name="tune"/>自动调参</button>
            <button class="primary" :disabled="busy || !valid"><Icon name="play"/>运行并保存</button>
          </div>
        </form>
      </div>
      <div class="metrics">
        <section class="panel metric" v-for="m in measures" :key="m.key">
          <i><Icon :name="m.icon"/></i>
          <div><span>{{m.label}}</span>
            <strong>{{!run?'—':run.metrics[m.key]?.toFixed(m.digits) ?? m.empty}}
              <small v-if="run?.metrics[m.key]!=null">{{m.unit}}</small>
            </strong>
            <p v-if="baseline">基线 {{baseline.metrics[m.key]?.toFixed(m.digits) ?? m.empty}} {{baseline.metrics[m.key]!=null?m.unit:''}}</p>
          </div>
        </section>
      </div>
    </template>
    <section class="panel records">
      <div class="row">
        <h2><Icon name="history"/>{{history?'已保存实验':'最近实验'}}</h2>
        <button v-if="!history" class="link" @click="showHistory(true)">全部记录<Icon name="arrow"/></button>
      </div>
      <div v-if="!visible.length" class="empty">点击“运行并保存”后，可在此回放实验或叠加波形。</div>
      <div class="table" v-else>
        <table>
          <thead><tr><th>实验时间</th><th>目标位置</th><th>固有频率</th><th>阻尼比</th><th>超调量</th><th>调节时间</th><th>操作</th></tr></thead>
          <tbody><tr v-for="item in visible" :key="item.id" :class="{current:saved && run?.id===item.id}">
            <td>{{new Date(item.created_utc).toLocaleString('zh-CN',{hour12:false})}}</td>
            <td>{{item.parameters.target_deg}}°</td><td>{{item.parameters.natural_hz}} Hz</td>
            <td>{{item.parameters.damping}}</td><td>{{item.metrics.overshoot_pct.toFixed(2)}}%</td>
            <td>{{item.metrics.settling_ms == null ? '未稳定':item.metrics.settling_ms+' ms'}}</td>
            <td><button :disabled="busy" @click="recall(item.id,false)">回放</button>
              <button :disabled="!ready" @click="recall(item.id,true)">对比</button>
              <a :href="'/api/runs/'+item.id+'/samples.csv'">CSV</a></td>
          </tr></tbody>
        </table>
      </div>
    </section>
  </main>
  <dialog ref="dialog" @cancel="busy && $event.preventDefault()">
    <div class="row">
      <h2>{{modal==='help'?'操作指南':'自动调参'}}</h2>
      <button class="icon-btn" aria-label="关闭" :disabled="busy" @click="dialog?.close()"><Icon name="close"/></button>
    </div>
    <template v-if="lab==='current'">
      <p>选择 Iq 或 Id 施加正负阶跃，另一轴给定为 0。2 ms 加入指令，14 ms 撤除。锁定转子用理想机械约束保持零转速，自由转动允许电机加速。</p>
      <p>带宽是控制器的 PI 配置值。扫描保持电流、轴和转子状态相同，逐个试算不同带宽。点击“对比”保留当前波形作为基线并预览选中参数。</p>
      <p>上升时间取目标的 10% 到 90%。调节时间从指令加入开始计算，要求进入 ±2% 后保持至撤除前且至少持续 1 ms。末段误差是撤除前 1 ms 的最大绝对偏差。</p>
      <p>预览和扫描不会写入实验记录。“运行并保存”后可导出全部 601 个点。仅限离线仿真。</p>
    </template>
    <template v-else-if="lab==='motor'">
      <p>本地运行 moteus 位置控制与 MJ5208 类电机模型。使用 24 V 母线、0.3 N·m 指令限幅、位置环 Ki = 0。预设会重置全部参数。当前没有接入硬件。</p>
      <p>负载在 400 ms 加入，600 ms 撤除。阴影标记加载区间。超调按前 400 ms 计算，窗口偏差为加载区间的最大绝对位置误差，转速与 Iq 取全程绝对峰值。</p>
      <p>固定基线后调整参数，紫线保留原主通道。拖选波形放大，双击复位。图中每 10 个周期显示 1 点，保存后可导出包含 30,001 个采样点的 CSV。</p>
    </template>
    <template v-else-if="modal==='help'">
      <p>当前使用独立二阶模型，所有操作都在本地完成。未连接控制板，模型参数不能直接写入电机。</p>
      <p>拖动滑块或输入数值可实时预览。点击“设为基线”后改变阻尼比，紫线会保留原始响应。悬停波形可查看采样值。</p>
      <p>时间按钮只改变曲线显示范围。指标按完整 1 秒计算，上升时间取 10% 到 90%，调节时间要求进入 ±2% 后保持至结束且至少 100 ms。</p>
      <p>点击“运行并保存”写入本地记录。记录页的“回放”载入旧参数，“对比”把历史曲线作为基线。</p>
    </template>
    <form v-else @submit.prevent="optimize">
      <p>固定目标位置和固有频率，搜索满足超调上限、调节时间最短的阻尼比。仅用于离线模型。</p>
      <div class="row"><label for="limit">超调上限（%）</label>
        <input id="limit" class="value" type="number" min="0" max="50" step="any" required v-model.number="limit" :disabled="busy" @input="search=undefined">
      </div>
      <div v-if="search" class="result">
        <p>扫描 {{search.count}} 组，{{search.feasible}} 组满足要求</p>
        <template v-if="search.best && run">
          <div class="row"><span>阻尼比</span><b>{{run.parameters.damping}} → {{search.best.parameters.damping}}</b></div>
          <div class="row"><span>超调量</span><b>{{run.metrics.overshoot_pct.toFixed(2)}}% → {{search.best.metrics.overshoot_pct.toFixed(2)}}%</b></div>
          <div class="row"><span>调节时间</span><b>{{run.metrics.settling_ms ?? '—'}} → {{search.best.metrics.settling_ms}} ms</b></div>
        </template>
        <p v-else>观察窗内无可行解，请尝试放宽上限或调整固有频率。</p>
      </div>
      <p v-if="error" role="alert">{{error}}</p>
      <button class="primary" v-if="search?.best" type="button" @click="apply">应用并对比</button>
      <button v-else class="primary" :disabled="busy">{{busy?'正在计算…':'开始搜索'}}</button>
    </form>
  </dialog>
  <Transition><div v-if="notice" class="toast" role="status"><Icon name="check"/>{{notice}}</div></Transition>
</template>
