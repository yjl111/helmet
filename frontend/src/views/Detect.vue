<template>
  <div class="page">
    <el-row :gutter="20">
      <!-- 左侧：上传 + 控制 -->
      <el-col :span="8">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">图片/视频检测</div>
              <div class="desc">上传图片或视频 → 执行检测 → 结果入库</div>
            </div>
            <el-switch v-model="detectOn" active-text="开始检测" inactive-text="关闭" />
          </div>

          <el-tabs v-model="tab" class="mt12">
            <el-tab-pane label="图片" name="image">
              <el-upload
                drag
                :auto-upload="false"
                :show-file-list="false"
                accept="image/*"
                :on-change="onPickImage"
              >
                <div style="padding:18px;text-align:center">
                  <div style="font-weight:800;font-size:14px">拖拽/点击上传图片</div>
                  <div style="color:#6b7280;margin-top:6px">支持 jpg/png/webp...</div>
                </div>
              </el-upload>

              <div v-if="previewUrl" class="preview">
                <div class="label">预览</div>
                <img :src="previewUrl" class="img" />
              </div>

              <el-button
                type="primary"
                style="width:100%;margin-top:12px"
                :disabled="!detectOn || !pickedFile"
                @click="doDetectImage"
              >
                执行图片检测
              </el-button>
            </el-tab-pane>

            <el-tab-pane label="视频" name="video">
              <el-upload
                drag
                :auto-upload="false"
                :show-file-list="false"
                accept="video/*"
                :on-change="onPickVideo"
              >
                <div style="padding:18px;text-align:center">
                  <div style="font-weight:800;font-size:14px">拖拽/点击上传视频</div>
                  <div style="color:#6b7280;margin-top:6px">支持 mp4/mov...</div>
                </div>
              </el-upload>

              <div v-if="videoName" class="preview">
                <div class="label">已选择视频</div>
                <div class="fileline">{{ videoName }}</div>
              </div>

              <el-button
                type="primary"
                style="width:100%;margin-top:12px"
                :disabled="!detectOn || !pickedVideo"
                @click="doDetectVideo"
              >
                执行视频检测
              </el-button>
            </el-tab-pane>
          </el-tabs>
        </el-card>

        <el-card class="card" style="margin-top:20px">
          <div class="title" style="font-size:16px">检测结果</div>
          <el-descriptions border :column="1" v-if="detectResult" class="mt12">
            <el-descriptions-item label="类型">{{ detectResult.media_type }}</el-descriptions-item>
            <el-descriptions-item label="结果">{{ detectResult.result }}</el-descriptions-item>
            <el-descriptions-item label="安全帽">{{ detectResult.helmet_ok ? "合规" : "违规" }}</el-descriptions-item>
            <el-descriptions-item label="反光衣">{{ detectResult.vest_ok ? "合规" : "违规" }}</el-descriptions-item>
            <el-descriptions-item label="违规类型">{{ detectResult.violation_type }}</el-descriptions-item>
            <el-descriptions-item label="原文件">
              <el-link v-if="detectResult.raw_url" :href="detectResult.raw_url" target="_blank">打开</el-link>
            </el-descriptions-item>
            <el-descriptions-item label="结果文件">
              <el-link v-if="detectResult.result_url" :href="detectResult.result_url" target="_blank">打开</el-link>
            </el-descriptions-item>
          </el-descriptions>
          <el-empty v-else description="暂无结果" />
        </el-card>
      </el-col>

      <!-- 右侧：结果展示 + 报告 -->
      <el-col :span="16">
        <el-card class="card">
          <div class="head">
            <div>
              <div class="title">结果展示</div>
              <div class="desc">图片显示标注图；视频请点击“结果文件”打开</div>
            </div>
          </div>

          <div v-if="detectResult?.media_type === 'image' && detectResult?.result_url" class="anno mt12">
            <img :src="detectResult.result_url" class="imgBig" />
          </div>
          <el-empty v-else description="请上传并执行检测" />
        </el-card>

        <el-card class="card" style="margin-top:20px">
          <div class="head">
            <div>
              <div class="title">最近检测报告</div>
              <div class="desc">GET /detect/recent</div>
            </div>
            <el-button @click="loadReports">刷新</el-button>
          </div>

          <el-table :data="reports" border stripe height="340" class="mt12">
            <el-table-column prop="created_at" label="时间" width="180" />
            <el-table-column prop="media_type" label="类型" width="90" />
            <el-table-column prop="result" label="结果" width="90">
              <template #default="{ row }">
                <el-tag :type="row.result === '合规' ? 'success' : 'danger'">{{ row.result }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="violation_type" label="违规类型" />
            <el-table-column label="结果文件" width="120">
              <template #default="{ row }">
                <el-link :href="normalizeUrl(row.image_path)" target="_blank">查看</el-link>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue"
import { ElMessage } from "element-plus"
import http from "../api/http"

const API_BASE = "http://127.0.0.1:8000"

const detectOn = ref(true)
const tab = ref("image")

const pickedFile = ref(null)
const previewUrl = ref("")
const pickedVideo = ref(null)
const videoName = ref("")

const detectResult = ref(null)
const reports = ref([])

function normalizeUrl(pathOrUrl) {
  if (!pathOrUrl) return ""
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) return pathOrUrl
  return `${API_BASE}${pathOrUrl}`
}

const onPickImage = (uploadFile) => {
  pickedFile.value = uploadFile.raw
  previewUrl.value = URL.createObjectURL(uploadFile.raw)
  detectResult.value = null
}

const onPickVideo = (uploadFile) => {
  pickedVideo.value = uploadFile.raw
  videoName.value = uploadFile.raw?.name || ""
  detectResult.value = null
}

const doDetectImage = async () => {
  try {
    const fd = new FormData()
    fd.append("file", pickedFile.value)
    const res = await http.post("/detect/image", fd, {
      headers: { "Content-Type": "multipart/form-data" }
    })
    detectResult.value = res.data
    ElMessage.success("图片检测完成")
    loadReports()
  } catch {
    ElMessage.error("检测失败：请检查后端/权重(best.pt)/类别名")
  }
}

const doDetectVideo = async () => {
  try {
    const fd = new FormData()
    fd.append("file", pickedVideo.value)
    const res = await http.post("/detect/video", fd, {
      headers: { "Content-Type": "multipart/form-data" }
    })
    detectResult.value = res.data
    ElMessage.success("视频检测完成")
    loadReports()
  } catch {
    ElMessage.error("检测失败：请检查后端/权重(best.pt)/opencv")
  }
}

const loadReports = async () => {
  const res = await http.get("/detect/recent?limit=20")
  reports.value = res.data || []
}

onMounted(loadReports)
</script>

<style scoped>
.page{padding:20px}
.card{border-radius:14px}
.head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.title{font-size:18px;font-weight:800}
.desc{color:#6b7280;font-size:13px;margin-top:6px}
.mt12{margin-top:12px}
.preview{margin-top:12px}
.label{font-weight:700;margin-bottom:8px}
.img{width:100%;border-radius:10px;border:1px solid #eee}
.fileline{padding:10px;border:1px solid #eee;border-radius:10px}
.anno{margin-top:12px}
.imgBig{width:100%;border-radius:12px;border:1px solid #eee}
</style>
