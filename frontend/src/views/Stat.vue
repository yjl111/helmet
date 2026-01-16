<template>
  <div class="page">
    <el-row :gutter="20">
      <el-col :span="24">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">数据统计（检测与训练）</div>
              <div class="desc">检测统计来自 MySQL（合规率/趋势/Top违规类型），训练历史来自 train_result</div>
            </div>
            <el-space>
              <el-select v-model="days" style="width:140px" @change="loadAll">
                <el-option label="近 7 天" :value="7" />
                <el-option label="近 14 天" :value="14" />
                <el-option label="近 30 天" :value="30" />
              </el-select>
              <el-button :loading="loading" @click="loadAll">刷新</el-button>
            </el-space>
          </div>

          <!-- 总览卡 -->
          <el-row :gutter="12" class="mt12">
            <el-col :span="6">
              <div class="kpi">
                <div class="kpi-name">总检测量</div>
                <div class="kpi-val">{{ summary.total ?? 0 }}</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="kpi">
                <div class="kpi-name">合规量</div>
                <div class="kpi-val">{{ summary.ok_cnt ?? 0 }}</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="kpi">
                <div class="kpi-name">违规量</div>
                <div class="kpi-val">{{ summary.bad_cnt ?? 0 }}</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="kpi">
                <div class="kpi-name">合规率</div>
                <div class="kpi-val">{{ toPercent(summary.ok_rate ?? 0) }}</div>
              </div>
            </el-col>
          </el-row>
        </el-card>
      </el-col>

      <!-- 趋势 + TOP -->
      <el-col :span="16" style="margin-top:20px">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">合规率趋势折线图</div>
              <div class="desc">GET /stats/detection/trend?days={{days}}</div>
            </div>
          </div>
          <div class="chart" ref="trendRef"></div>
        </el-card>
      </el-col>

      <el-col :span="8" style="margin-top:20px">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">Top 违规类型</div>
              <div class="desc">GET /stats/violations/top?days={{days}}&topn=5</div>
            </div>
          </div>
          <div class="chart" ref="topRef"></div>
        </el-card>
      </el-col>

      <!-- 最近检测记录 -->
      <el-col :span="24" style="margin-top:20px">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">最近检测记录</div>
              <div class="desc">GET /detect/recent?limit=20</div>
            </div>
          </div>

          <el-table :data="recent" border stripe height="320">
            <el-table-column prop="created_at" label="时间" width="180" />
            <el-table-column prop="media_type" label="类型" width="90" />
            <el-table-column prop="result" label="结果" width="90">
              <template #default="{ row }">
                <el-tag :type="row.result === '合规' ? 'success' : 'danger'">{{ row.result }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="violation_type" label="违规类型" />
            <el-table-column label="结果文件" width="140">
              <template #default="{ row }">
                <el-link :href="normalizeUrl(row.image_path)" target="_blank">查看</el-link>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- 训练历史对比（可选展示） -->
      <el-col :span="24" style="margin-top:20px">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">训练历史（对比分析）</div>
              <div class="desc">GET /train/history（可用于多次训练对比）</div>
            </div>
          </div>

          <el-table :data="trainHistory" border stripe height="280">
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="model" label="模型" width="90" />
            <el-table-column prop="epochs" label="E" width="70" />
            <el-table-column prop="loss" label="loss" width="90" />
            <el-table-column prop="map" label="mAP" width="90" />
            <el-table-column prop="precision_val" label="P" width="80" />
            <el-table-column prop="recall_val" label="R" width="80" />
            <el-table-column prop="f1" label="F1" width="80" />
            <el-table-column prop="duration" label="耗时(s)" width="100" />
            <el-table-column prop="train_time" label="训练时间" />
          </el-table>
        </el-card>
      </el-col>

    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from "vue"
import { ElMessage } from "element-plus"
import * as echarts from "echarts"
import http from "../api/http"

const API_BASE = "http://127.0.0.1:8000"

const days = ref(7)
const loading = ref(false)

const summary = ref({})
const trend = ref([])
const top = ref([])
const recent = ref([])
const trainHistory = ref([])

const trendRef = ref(null)
const topRef = ref(null)

let trendChart, topChart

function normalizeUrl(pathOrUrl) {
  if (!pathOrUrl) return ""
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) return pathOrUrl
  return `${API_BASE}${pathOrUrl}`
}

function toPercent(x) {
  const v = Number(x || 0) * 100
  return `${v.toFixed(2)}%`
}

function initCharts() {
  trendChart = echarts.init(trendRef.value)
  topChart = echarts.init(topRef.value)

  trendChart.setOption({
    title: { text: "合规率趋势", left: "center" },
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 20, top: 50, bottom: 35 },
    xAxis: { type: "category", data: [] },
    yAxis: { type: "value", min: 0, max: 1 },
    series: [{ type: "line", data: [] }]
  })

  topChart.setOption({
    title: { text: "Top 违规类型", left: "center" },
    tooltip: { trigger: "axis" },
    grid: { left: 60, right: 20, top: 50, bottom: 35 },
    xAxis: { type: "value" },
    yAxis: { type: "category", data: [] },
    series: [{ type: "bar", data: [] }]
  })

  window.addEventListener("resize", resizeCharts)
}

function resizeCharts() {
  trendChart?.resize()
  topChart?.resize()
}

function renderCharts() {
  const x = trend.value.map(i => i.d)
  const y = trend.value.map(i => Number(i.ok_rate || 0))
  trendChart?.setOption({ xAxis: { data: x }, series: [{ data: y }] })

  const ycat = top.value.map(i => i.violation_type || "未知")
  const xval = top.value.map(i => Number(i.cnt || 0))
  topChart?.setOption({ yAxis: { data: ycat }, series: [{ data: xval }] })
}

async function loadAll() {
  loading.value = true
  try {
    const [s1, s2, s3, s4, s5] = await Promise.all([
      http.get(`/stats/detection?days=${days.value}`),
      http.get(`/stats/detection/trend?days=${days.value}`),
      http.get(`/stats/violations/top?days=${days.value}&topn=5`),
      http.get(`/detect/recent?limit=20`),
      http.get(`/train/history`)
    ])

    summary.value = s1.data || {}
    trend.value = Array.isArray(s2.data) ? s2.data : []
    top.value = Array.isArray(s3.data) ? s3.data : []
    recent.value = Array.isArray(s4.data) ? s4.data : []
    trainHistory.value = Array.isArray(s5.data) ? s5.data : []

    renderCharts()
  } catch (e) {
    ElMessage.error("统计加载失败：请检查 token/后端接口")
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  initCharts()
  loadAll()
})

onBeforeUnmount(() => {
  window.removeEventListener("resize", resizeCharts)
  try { trendChart?.dispose(); topChart?.dispose() } catch {}
})
</script>

<style scoped>
.page { padding: 20px; }
.card { border-radius: 14px; }
.mt12 { margin-top: 12px; }
.head { display:flex; justify-content: space-between; align-items:flex-start; gap:12px; }
.title { font-size: 18px; font-weight: 800; line-height: 1.2; }
.desc { margin-top: 6px; color: #6b7280; font-size: 13px; }

.kpi {
  background: linear-gradient(180deg, #ffffff, #f6f8ff);
  border: 1px solid #eef2f7;
  border-radius: 14px;
  padding: 14px;
}
.kpi-name { color:#6b7280; font-size: 13px; }
.kpi-val { margin-top: 8px; font-size: 26px; font-weight: 900; }

.chart {
  margin-top: 12px;
  height: 360px;
  border: 1px solid #eef2f7;
  border-radius: 12px;
}
</style>
