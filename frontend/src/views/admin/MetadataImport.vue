<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Check, DocumentAdd, Download, UploadFilled } from '@element-plus/icons-vue'
import { galleryApi } from '../../api/gallery'

const selectedFile = ref(null)
const uploading = ref(false)
const committing = ref(false)
const templateDownloading = ref(false)
const templateFormat = ref('xlsx')
const result = ref(null)
const templateFormats = [
  { label: 'Excel xlsx', value: 'xlsx' },
  { label: 'CSV', value: 'csv' },
  { label: 'JSON', value: 'json' },
  { label: 'Excel xlsm', value: 'xlsm' }
]
const templateExtensions = new Set(templateFormats.map((item) => item.value))

const canCommit = computed(() => Boolean(selectedFile.value && result.value && result.value.error_rows === 0))
const hasResult = computed(() => Boolean(result.value))
const templateFilename = computed(() => {
  const extension = templateExtensions.has(templateFormat.value) ? templateFormat.value : 'xlsx'
  return `metadata-import-template.${extension}`
})

function handleFileChange(file) {
  selectedFile.value = file.raw || file
  result.value = null
}

function buildFormData() {
  const data = new FormData()
  data.append('file', selectedFile.value)
  return data
}

async function previewImport() {
  if (!selectedFile.value) {
    ElMessage.warning('Please select a CSV, JSON or Excel file')
    return
  }
  uploading.value = true
  try {
    result.value = await galleryApi.importMetadata(buildFormData(), true)
    if (result.value.error_rows) {
      ElMessage.warning(`Pre-check done — ${result.value.error_rows} rows need attention`)
    } else {
      ElMessage.success('Pre-check passed, ready to import')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Pre-check failed')
  } finally {
    uploading.value = false
  }
}

async function commitImport() {
  if (!canCommit.value) return
  committing.value = true
  try {
    result.value = await galleryApi.importMetadata(buildFormData(), false)
    ElMessage.success('Import complete')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Import failed')
  } finally {
    committing.value = false
  }
}

async function downloadTemplate() {
  templateDownloading.value = true
  try {
    const blob = await galleryApi.metadataImportTemplate(templateFormat.value)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = templateFilename.value
    document.body.appendChild(link)
    link.click()
    window.setTimeout(() => {
      link.remove()
      URL.revokeObjectURL(url)
    }, 1000)
    ElMessage.success('Template downloaded')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Template download failed')
  } finally {
    templateDownloading.value = false
  }
}
</script>

<template>
  <div class="admin-card metadata-import-page">
    <div class="metadata-import-layout">
      <section class="metadata-import-panel">
        <div class="section-title">
          <div>
            <h2>Import file</h2>
            <span class="muted">Download the template, fill it in, then upload it for a pre-check. Supports CSV, JSON, XLSX, XLSM.</span>
          </div>
        </div>
        <div class="metadata-template-toolbar">
          <el-select v-model="templateFormat" style="width: 150px">
            <el-option v-for="item in templateFormats" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
          <el-button :icon="Download" :loading="templateDownloading" @click="downloadTemplate">Download template</el-button>
        </div>
        <el-upload
          drag
          :auto-upload="false"
          :show-file-list="false"
          accept=".csv,.json,.xlsx,.xlsm"
          :on-change="handleFileChange"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">{{ selectedFile ? selectedFile.name : 'Drag a metadata file here or click to select' }}</div>
          <template #tip>
            <div class="el-upload__tip">Upload the file for a pre-check first and confirm there are no errors before importing.</div>
          </template>
        </el-upload>
        <div class="metadata-import-actions">
          <el-button :icon="DocumentAdd" :loading="uploading" :disabled="!selectedFile" @click="previewImport">Pre-check file</el-button>
          <el-button type="primary" :icon="Check" :loading="committing" :disabled="!canCommit" @click="commitImport">Confirm import</el-button>
        </div>
      </section>

      <section class="metadata-import-panel metadata-import-help">
        <div class="section-title">
          <div>
            <h2>Matching rules</h2>
            <span class="muted">Import does not create new tables — it writes directly into existing works and characters.</span>
          </div>
        </div>
        <el-descriptions :column="1" border>
          <el-descriptions-item label="Work fields">`work_name` is required; `work_original_name`, `work_description`, `work_tagline` and others are optional.</el-descriptions-item>
          <el-descriptions-item label="Character fields">Fill in `character_name` to import a character; leave it empty to import only the work.</el-descriptions-item>
          <el-descriptions-item label="Work matching">Matches exactly on `work_name`; updates if it exists, creates it if not.</el-descriptions-item>
          <el-descriptions-item label="Character matching">Matches on `work_name + character_name`; updates if it exists, creates it if not.</el-descriptions-item>
          <el-descriptions-item label="Excel support">Supports `.xlsx/.xlsm`; the backend needs `openpyxl` installed.</el-descriptions-item>
        </el-descriptions>
      </section>
    </div>

    <section v-if="hasResult" class="metadata-import-result">
      <div class="section-title">
        <div>
          <h2>{{ result.dry_run ? 'Pre-check results' : 'Import results' }}</h2>
          <span class="muted">{{ result.total_rows }} rows total, {{ result.valid_rows }} valid, {{ result.error_rows }} with errors.</span>
        </div>
      </div>
      <div class="stats-grid metadata-import-stats">
        <div class="stat-card">
          <span class="muted">Works created</span>
          <strong>{{ result.works_created }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Works updated</span>
          <strong>{{ result.works_updated }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Create character</span>
          <strong>{{ result.characters_created }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Characters updated</span>
          <strong>{{ result.characters_updated }}</strong>
        </div>
      </div>
      <el-table :data="result.rows" row-key="row_number">
        <el-table-column prop="row_number" label="Row" width="80" />
        <el-table-column prop="status" label="Status" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'ok' ? 'success' : 'danger'">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="action" label="Action" width="160" />
        <el-table-column prop="work_name" label="Work" min-width="180" />
        <el-table-column prop="character_name" label="Character" min-width="180" />
        <el-table-column prop="message" label="Description" min-width="220" />
      </el-table>
    </section>
  </div>
</template>
