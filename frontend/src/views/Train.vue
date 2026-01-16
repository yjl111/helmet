<template>
  <div class="page">
    <el-row :gutter="20">
      <!-- 左侧：训练参数 + 数据集管理 -->
      <el-col :span="8">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">模型训练（YOLOv8）</div>
              <div class="desc">JWT + WebSocket 实时推送训练曲线</div>
            </div>
            <el-tag :type="wsConnected ? 'success' : 'danger'">
              {{ wsConnected ? 'WS已连接' : 'WS未连接' }}
            </el-tag>
          </div>

          <el-form label-width="90px" class="mt12">
            <el-form-item label="模型">
              <el-select v-model="form.model" style="width:100%">
                <el-option label="yolov8n" value="yolov8n" />
                <el-option label="yolov8s" value="yolov8s" />
                <el-option label="yolov8m" value="yolov8m" />
              </el-select>
            </el-form-item>

            <el-form-item label="epochs">
              <el-input-number v-model="form.epochs" :min="1" :max="500" style="width:100%" />
            </el-form-item>

            <el-form-item label="batch">
              <el-input-number v-model="form.batch" :min="1" :max="128" style="width:100%" />
            </el-form-item>

            <el-form-item label="imgsz">
              <el-input-number v-model="form.imgsz" :min="320" :max="1280" :step="32" style="width:100%" />
            </el-form-item>

            <el-form-item label="lr">
              <el-input-number v-model="form.lr" :min="0.00001" :max="1" :step="0.001" :precision="5" style="width:100%" />
            </el-form-item>

            <el-form-item label="data.yml">
              <el-input v-model="form.data_yaml" placeholder="datasets/data.yml" />
              <div class="hint">建议上传 data.yml 后自动填写为 datasets/data.yml</div>
            </el-form-item>

            <el-space style="width:100%" direction="vertical" size="10">
              <el-button type="primary" :loading="starting" style="width:100%" @click="startTrain">
                开始训练
              </el-button>
              <el-button type="danger" :loading="stopping" style="width:100%" @click="stopTrain">
                停止训练
              </el-button>
              <el-button style="width:100%" @click="loadHistory">
                刷新训练历史
              </el-button>
            </el-space>
          </el-form>

          <el-divider />

          <!-- 数据集管理 -->
          <div class="title" style="font-size:16px">数据集管理</div>
          <div class="desc">上传 data.yml + 上传 train/val 图片（支持多选、删除、清空）</div>

          <el-alert
            :type="yamlExists ? 'success' : 'warning'"
            :title="yamlExists ? 'data.yml 已存在（可直接训练）' : '未检测到 data.yml，请先上传'"
            show-icon
            style="margin-top:10px"
          />

          <!-- 上传 data.yml -->
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept=".yml,.yaml"
            :on-change="uploadYaml"
            style="margin-top:10px"
          >
            <el-button :loading="uploadingYaml" style="width:100%">上传 data.yml</el-button>
          </el-upload>

          <!-- 选择 train 图片（真多选：先选后传） -->
          <el-upload
            multiple
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onPickTrain"
            style="margin-top:10px"
          >
            <el-button style="width:100%">选择图片加入 train（可多选）</el-button>
          </el-upload>

          <el-space v-if="pickedTrain.length" style="width:100%;margin-top:10px" direction="vertical" size="8">
            <div class="mini">
              已选 train：{{ pickedTrain.length }} 张
              <el-button link type="danger" @click="pickedTrain=[]">清空已选</el-button>
            </div>
            <el-button type="primary" :loading="uploadingTrain" style="width:100%" @click="uploadPicked('train')">
              上传已选 train 图片
            </el-button>
          </el-space>

          <!-- 选择 val 图片（真多选：先选后传） -->
          <el-upload
            multiple
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onPickVal"
            style="margin-top:10px"
          >
            <el-button style="width:100%">选择图片加入 val（可多选）</el-button>
          </el-upload>

          <el-space v-if="pickedVal.length" style="width:100%;margin-top:10px" direction="vertical" size="8">
            <div class="mini">
              已选 val：{{ pickedVal.length }} 张
              <el-button link type="danger" @click="pickedVal=[]">清空已选</el-button>
            </div>
            <el-button type="primary" :loading="uploadingVal" style="width:100%" @click="uploadPicked('val')">
              上传已选 val 图片
            </el-button>
          </el-space>

          <el-row :gutter="10" style="margin-top:10px">
            <el-col :span="12">
              <el-button style="width:100%" @click="loadDatasetList">刷新列表</el-button>
            </el-col>
            <el-col :span="12">
              <el-button type="warning" style="width:100%" @click="clearSplit('train')">清空 train</el-button>
            </el-col>
          </el-row>

          <el-button type="warning" style="width:100%;margin-top:10px" @click="clearSplit('val')">
            清空 val
          </el-button>

          <el-collapse style="margin-top:10px">
            <el-collapse-item title="train 图片列表（可删除）" name="1">
              <el-table :data="trainImgs" border stripe height="220">
                <el-table-column prop="name" label="文件名" />
                <el-table-column prop="size" label="大小" width="100" />
                <el-table-column label="操作" width="90">
                  <template #default="{ row }">
                    <el-button type="danger" size="small" @click="deleteImg(row.name,'train')">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-collapse-item>

            <el-collapse-item title="val 图片列表（可删除）" name="2">
              <el-table :data="valImgs" border stripe height="220">
                <el-table-column prop="name" label="文件名" />
                <el-table-column prop="size" label="大小" width="100" />
                <el-table-column label="操作" width="90">
                  <template #default="{ row }">
                    <el-button type="danger" size="small" @click="deleteImg(row.name,'val')">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-collapse-item>
          </el-collapse>
        </el-card>

        <el-card class="card" style="margin-top:20px">
          <div class="head">
            <div>
              <div class="title">训练历史（最近）</div>
              <div class="desc">GET /train/history</div>
            </div>
          </div>

          <el-table :data="history" border stripe height="280">
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="model" label="模型" width="90" />
            <el-table-column prop="epochs" label="E" width="70" />
            <el-table-column prop="loss" label="loss" width="90" />
            <el-table-column prop="map" label="mAP" width="90" />
            <el-table-column prop="train_time" label="时间" />
          </el-table>
        </el-card>
      </el-col>

      <!-- 右侧：曲线 + 日志 -->
      <el-col :span="16">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">实时训练曲线（WebSocket）</div>
              <div class="desc">推送：loss / mAP / precision / recall / F1</div>
            </div>
            <el-space>
              <el-button @click="clearSeries">清空曲线</el-button>
              <el-button @click="connectWS(true)">重连 WS</el-button>
            </el-space>
          </div>

          <div class="grid">
            <div class="chart" ref="lossRef"></div>
            <div class="chart" ref="mapRef"></div>
            <div class="chart" ref="prRef"></div>
            <div class="chart" ref="f1Ref"></div>
          </div>
        </el-card>

        <el-card class="card" style="margin-top:20px">
          <div class="head">
            <div>
              <div class="title">训练日志</div>
              <div class="desc">用于答辩演示：实时状态与异常信息</div>
            </div>
            <el-button @click="logs=[]">清空日志</el-button>
          </div>

          <div class="logbox">
            <div v-for="(l, idx) in logs" :key="idx" class="logline">{{ l }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount } from "vue"
import { ElMessage, ElMessageBox } from "element-plus"
import * as echarts from "echarts"
import http from "../api/http"

const WS_URL = "ws://127.0.0.1:8000/ws/train"

const ws = ref(null)
const wsConnected = ref(false)

// 自动重连
let retryTimer = null
let retryCount = 0
const MAX_RETRY = 30  // 最多重试 30 次（约1分钟）
const RETRY_MS = 2000

const starting = ref(false)
const stopping = ref(false)
const logs = ref([])

const form = reactive({
  model: "yolov8n",
  epochs: 50,
  batch: 16,
  imgsz: 640,
  lr: 0.01,
  data_yaml: "datasets/data.yml"
})

const history = ref([])

// Dataset
const yamlExists = ref(false)
const trainImgs = ref([])
const valImgs = ref([])

const uploadingYaml = ref(false)
const uploadingTrain = ref(false)
const uploadingVal = ref(false)

// 真多选：暂存
const pickedTrain = ref([]) // File[]
const pickedVal = ref([])   // File[]

function pushLog(msg) {
  const t = new Date().toLocaleTimeString()
  logs.value.unshift(`[${t}] ${msg}`)
}

// ----- Charts -----
const lossRef = ref(null)
const mapRef = ref(null)
const prRef = ref(null)
const f1Ref = ref(null)

let lossChart, mapChart, prChart, f1Chart

const series = reactive({
  x: [],
  loss: [],
  map: [],
  precision: [],
  recall: [],
  f1: []
})

function initCharts() {
  lossChart = echarts.init(lossRef.value)
  mapChart = echarts.init(mapRef.value)
  prChart = echarts.init(prRef.value)
  f1Chart = echarts.init(f1Ref.value)

  const base = (title, yName) => ({
    title: { text: title, left: "center" },
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 20, top: 50, bottom: 35 },
    xAxis: { type: "category", data: series.x },
    yAxis: { type: "value", name: yName },
    series: [{ type: "line", data: [] }]
  })

  lossChart.setOption(base("Loss 曲线", "loss"))
  mapChart.setOption(base("mAP 曲线", "mAP"))
  prChart.setOption({
    title: { text: "Precision / Recall", left: "center" },
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 20, top: 50, bottom: 35 },
    xAxis: { type: "category", data: series.x },
    yAxis: { type: "value" },
    legend: { top: 26 },
    series: [
      { name: "precision", type: "line", data: [] },
      { name: "recall", type: "line", data: [] }
    ]
  })
  f1Chart.setOption(base("F1 曲线", "F1"))

  window.addEventListener("resize", resizeCharts)
}

function resizeCharts() {
  lossChart?.resize()
  mapChart?.resize()
  prChart?.resize()
  f1Chart?.resize()
}

function renderCharts() {
  lossChart?.setOption({ xAxis: { data: series.x }, series: [{ data: series.loss }] })
  mapChart?.setOption({ xAxis: { data: series.x }, series: [{ data: series.map }] })
  prChart?.setOption({
    xAxis: { data: series.x },
    series: [
      { name: "precision", data: series.precision },
      { name: "recall", data: series.recall }
    ]
  })
  f1Chart?.setOption({ xAxis: { data: series.x }, series: [{ data: series.f1 }] })
}

function clearSeries() {
  series.x = []
  series.loss = []
  series.map = []
  series.precision = []
  series.recall = []
  series.f1 = []
  renderCharts()
  ElMessage.success("曲线已清空")
}

// force=true：手动重连，清空重试计数
function connectWS(force = false) {
  if (force) retryCount = 0
  if (retryTimer) { clearTimeout(retryTimer); retryTimer = null }

  try { ws.value?.close() } catch {}

  const token = localStorage.getItem("token")
  if (!token) {
    wsConnected.value = false
    pushLog("未登录：缺少 token")
    return
  }

  ws.value = new WebSocket(`${WS_URL}?token=${token}`)

  ws.value.onopen = () => {
    wsConnected.value = true
    retryCount = 0
    pushLog("WebSocket 已连接")
  }

  ws.value.onclose = () => {
    wsConnected.value = false
    pushLog("WebSocket 已断开")
    scheduleReconnect()
  }

  ws.value.onerror = () => {
    wsConnected.value = false
    pushLog("WebSocket 错误")
  }

  ws.value.onmessage = (ev) => {
    let data = null
    try { data = JSON.parse(ev.data) } catch { pushLog(ev.data); return }

    if (data.type === "log") { pushLog(data.msg); return }
    if (data.type === "error") { pushLog("训练错误: " + data.msg); return }
    if (data.type === "done") { pushLog("训练完成"); loadHistory(); return }

    if (data.type === "progress") {
      const e = data.epoch ?? (series.x.length + 1)
      series.x.push(String(e))
      series.loss.push(Number(data.loss ?? 0))
      series.map.push(Number(data.map ?? 0))
      series.precision.push(Number(data.precision ?? 0))
      series.recall.push(Number(data.recall ?? 0))
      series.f1.push(Number(data.f1 ?? 0))
      renderCharts()
      return
    }

    pushLog(JSON.stringify(data))
  }
}

function scheduleReconnect() {
  if (retryTimer) return
  if (retryCount >= MAX_RETRY) {
    pushLog("WS 重连次数已达上限，请手动点击重连")
    return
  }
  retryCount += 1
  retryTimer = setTimeout(() => {
    retryTimer = null
    pushLog(`WS 尝试重连... (${retryCount}/${MAX_RETRY})`)
    connectWS(false)
  }, RETRY_MS)
}

async function startTrain() {
  starting.value = true
  try {
    await http.post("/train/start", form)
    ElMessage.success("已发送开始训练")
    pushLog("开始训练请求已发送")
  } catch (e) {
    ElMessage.error("开始训练失败：请检查 token/后端")
  } finally {
    starting.value = false
  }
}

async function stopTrain() {
  stopping.value = true
  try {
    await http.post("/train/stop")
    ElMessage.success("已发送停止请求")
    pushLog("停止训练请求已发送")
  } catch {
    ElMessage.error("停止失败：请检查 token/后端")
  } finally {
    stopping.value = false
  }
}

async function loadHistory() {
  try {
    const res = await http.get("/train/history")
    history.value = Array.isArray(res.data) ? res.data : []
  } catch {
    ElMessage.error("拉取训练历史失败：请检查 token/后端")
  }
}

// ===== Dataset =====
async function checkYaml() {
  try {
    const res = await http.get("/dataset/yaml_status")
    yamlExists.value = !!res.data?.exists
  } catch {
    yamlExists.value = false
  }
}

async function uploadYaml(uploadFile) {
  try {
    uploadingYaml.value = true
    const fd = new FormData()
    fd.append("file", uploadFile.raw)
    const res = await http.post("/dataset/upload_yaml", fd, {
      headers: { "Content-Type": "multipart/form-data" },
    })
    form.data_yaml = res.data?.data_yaml || "datasets/data.yml"
    await checkYaml()
    ElMessage.success("data.yml 上传成功，已自动填入训练路径")
  } catch {
    ElMessage.error("data.yml 上传失败（请检查JWT/后端接口）")
  } finally {
    uploadingYaml.value = false
  }
}

// 真多选：收集而不是立刻上传
function onPickTrain(file) {
  if (file?.raw) pickedTrain.value.push(file.raw)
  ElMessage.success(`已加入 train：${file.name}`)
}
function onPickVal(file) {
  if (file?.raw) pickedVal.value.push(file.raw)
  ElMessage.success(`已加入 val：${file.name}`)
}

async function uploadPicked(split) {
  const files = split === "train" ? pickedTrain.value : pickedVal.value
  if (!files.length) return ElMessage.warning("请先选择图片")

  const loadingRef = split === "train" ? uploadingTrain : uploadingVal
  try {
    loadingRef.value = true
    const fd = new FormData()
    files.forEach(f => fd.append("files", f))

    const res = await http.post(`/dataset/upload_images?split=${split}`, fd, {
      headers: { "Content-Type": "multipart/form-data" },
    })
    ElMessage.success(`上传完成（${split}）：保存 ${res.data.saved_count}，跳过 ${res.data.skipped}`)
    if (split === "train") pickedTrain.value = []
    else pickedVal.value = []
    await loadDatasetList()
  } catch {
    ElMessage.error("图片上传失败")
  } finally {
    loadingRef.value = false
  }
}

async function loadDatasetList() {
  try {
    const [a, b] = await Promise.all([
      http.get("/dataset/list?split=train"),
      http.get("/dataset/list?split=val"),
    ])
    trainImgs.value = a.data || []
    valImgs.value = b.data || []
  } catch {
    // ignore
  }
}

async function deleteImg(name, split = "train") {
  try {
    await ElMessageBox.confirm(`确定删除 ${name} ?`, "删除确认", { type: "warning" })
    await http.delete(`/dataset/delete?split=${split}&filename=${encodeURIComponent(name)}`)
    ElMessage.success("已删除")
    await loadDatasetList()
  } catch {}
}

async function clearSplit(split) {
  try {
    await ElMessageBox.confirm(`确定清空 ${split} 目录所有图片？`, "清空确认", { type: "warning" })
    const res = await http.delete(`/dataset/clear?split=${split}`)
    ElMessage.success(`已清空 ${split}：删除 ${res.data.deleted} 张`)
    await loadDatasetList()
  } catch {}
}

onMounted(() => {
  initCharts()
  connectWS()
  loadHistory()
  checkYaml()
  loadDatasetList()
})

onBeforeUnmount(() => {
  window.removeEventListener("resize", resizeCharts)
  if (retryTimer) { clearTimeout(retryTimer); retryTimer = null }
  try { ws.value?.close() } catch {}
  try { lossChart?.dispose(); mapChart?.dispose(); prChart?.dispose(); f1Chart?.dispose() } catch {}
})
</script>

<style scoped>
.page { padding: 20px; }
.card { border-radius: 14px; }
.mt12 { margin-top: 12px; }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.title { font-size: 18px; font-weight: 800; line-height: 1.2; }
.desc { margin-top: 6px; color: #6b7280; font-size: 13px; }
.hint { margin-top: 6px; color: #6b7280; font-size: 12px; }
.mini { color:#6b7280; font-size:12px; display:flex; justify-content:space-between; align-items:center; }

.grid {
  margin-top: 12px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.chart {
  height: 260px;
  border: 1px solid #eef2f7;
  border-radius: 12px;
}
.logbox {
  margin-top: 10px;
  height: 280px;
  overflow: auto;
  background: #0b1020;
  border-radius: 12px;
  padding: 12px;
  color: #e5e7eb;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
  font-size: 12px;
}
.logline { margin-bottom: 6px; white-space: pre-wrap; }
</style>
