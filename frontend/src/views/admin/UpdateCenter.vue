<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, Refresh, VideoPlay } from '@element-plus/icons-vue'
import { galleryApi } from '../../api/gallery'

const checkLoading = ref(false)
const taskLoading = ref(false)
const starting = ref(false)
const updateInfo = ref(null)
const tasks = ref([])
const selectedTaskId = ref('')
const taskPage = ref(1)
const taskPageSize = 8
const taskTotal = ref(0)
const hasRunningTask = ref(false)
let pollingTimer = null
let pollingActive = false
let pollingGeneration = 0
let taskRequestSeq = 0
let taskLoadingSeq = 0
let updateCheckRequestSeq = 0

const runningStatuses = new Set(['queued', 'starting', 'downloading', 'verifying', 'prepared', 'backup', 'upgrading', 'restarting'])
const latestRelease = computed(() => updateInfo.value?.latest_release || {})
const latestVersion = computed(() => latestRelease.value.version || 'Unknown')
const currentVersion = computed(() => updateInfo.value?.current_version || 'Unknown')
const updateAvailable = computed(() => Boolean(updateInfo.value?.update_available))
const updateExecutionStatus = computed(() => updateInfo.value?.update_execution_status || {})
const updateExecutionModeText = computed(() => {
  if (!updateExecutionStatus.value.dry_run_available) return 'Unavailable'
  if (!updateExecutionStatus.value.available) return 'Verify only'
  return updateInfo.value?.update_execution_mode === 'launcher' ? 'Built-in update' : 'Local task'
})
const updateExecutionSeverityType = computed(() => {
  if (updateExecutionStatus.value.severity === 'ok') return 'success'
  if (updateExecutionStatus.value.severity === 'danger') return 'danger'
  return 'warning'
})
const updateExecutionHint = computed(() => {
  if (!updateInfo.value) return 'Waiting to check the update environment'
  const details = [...(updateExecutionStatus.value.issues || []), ...(updateExecutionStatus.value.warnings || [])]
  return details[0] || updateExecutionStatus.value.message || 'Update environment OK'
})
const canDryRun = computed(() => Boolean(latestRelease.value.available && updateExecutionStatus.value.dry_run_available && !hasRunningTask.value))
const canUpgrade = computed(() => Boolean(updateAvailable.value && updateExecutionStatus.value.available && !hasRunningTask.value))
const statusText = computed(() => {
  if (!updateInfo.value) return 'Not checked'
  if (!latestRelease.value.available) return 'Check failed'
  return updateAvailable.value ? 'New version available' : 'Up to date'
})
const runningTask = computed(() => tasks.value.find((task) => runningStatuses.has(task.status)))
const selectedTask = computed(() => tasks.value.find((task) => task.id === selectedTaskId.value) || runningTask.value || tasks.value[0] || null)
const selectedTaskLog = computed(() => selectedTask.value?.log?.slice(-120) || [])

function statusLabel(status) {
  return {
    queued: 'Waiting',
    starting: 'Starting',
    downloading: 'Downloading',
    verifying: 'Verifying',
    prepared: 'Waiting to install',
    backup: 'Backing up',
    upgrading: 'Installing',
    restarting: 'Restarting',
    success: 'Done',
    failed: 'Failed'
  }[status] || status
}

function statusType(status) {
  if (status === 'success') return 'success'
  if (status === 'failed') return 'danger'
  if (runningStatuses.has(status)) return 'warning'
  return 'info'
}

function formatTime(value) {
  if (!value) return 'Not started'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('en-US')
}

async function loadUpdateCheck() {
  const seq = ++updateCheckRequestSeq
  checkLoading.value = true
  try {
    const data = await galleryApi.checkUpdates()
    if (seq !== updateCheckRequestSeq) return
    updateInfo.value = data
  } catch (error) {
    if (seq === updateCheckRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to check for updates')
  } finally {
    if (seq === updateCheckRequestSeq) checkLoading.value = false
  }
}

async function loadTasks({ silent = false } = {}) {
  const seq = ++taskRequestSeq
  const loadingSeq = silent ? null : ++taskLoadingSeq
  if (loadingSeq !== null) taskLoading.value = true
  try {
    const data = await galleryApi.updateTasks({ page: taskPage.value, page_size: taskPageSize })
    if (seq !== taskRequestSeq) return
    tasks.value = data.items || []
    taskTotal.value = Number(data.total || 0)
    hasRunningTask.value = Boolean(data.has_running_task)
    if (!tasks.value.length && taskTotal.value && taskPage.value > 1) {
      taskPage.value = Math.ceil(taskTotal.value / taskPageSize)
      await loadTasks({ silent })
      return
    }
    if (!selectedTaskId.value || !tasks.value.some((task) => task.id === selectedTaskId.value)) {
      selectedTaskId.value = tasks.value[0]?.id || ''
    }
  } catch (error) {
    if (!silent && seq === taskRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load update tasks')
  } finally {
    if (loadingSeq !== null && loadingSeq === taskLoadingSeq) taskLoading.value = false
  }
}

function changeTaskPage(page) {
  if (page === taskPage.value) return
  taskPage.value = page
  void loadTasks()
}

async function refreshAll() {
  await Promise.all([loadUpdateCheck(), loadTasks()])
}

async function createTask(dryRun) {
  if (!latestRelease.value.available) {
    ElMessage.warning('Please complete the update check first')
    return
  }
  if (!dryRun && !updateAvailable.value) {
    ElMessage.info('Already on the latest version')
    return
  }
  if (dryRun && !updateExecutionStatus.value.dry_run_available) {
    ElMessage.warning(updateExecutionHint.value)
    return
  }
  if (!dryRun && !updateExecutionStatus.value.available) {
    ElMessage.warning(`Full update not ready: ${updateExecutionHint.value}`)
    return
  }
  if (!dryRun) {
    const confirmed = await ElMessageBox.confirm(
      'The update first backs up and verifies the package, then replaces program files, runs database migrations and restarts the service. The admin panel may briefly disconnect during the update.',
      'Confirm update',
      {
        confirmButtonText: 'Start update',
        cancelButtonText: 'Cancel',
        type: 'warning'
      }
    ).then(() => true).catch(() => false)
    if (!confirmed) return
  }
  starting.value = true
  try {
    const task = await galleryApi.createUpdateTask({
      version: latestRelease.value.version,
      dry_run: dryRun,
      force: dryRun
    })
    ElMessage.success(dryRun ? 'Download verification started' : 'Update started')
    selectedTaskId.value = task.id
    taskPage.value = 1
    hasRunningTask.value = runningStatuses.has(task.status)
    await loadTasks({ silent: true })
    startPolling()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to create update task')
    await loadTasks()
  } finally {
    starting.value = false
  }
}

function stopPolling() {
  pollingActive = false
  pollingGeneration += 1
  if (pollingTimer) window.clearTimeout(pollingTimer)
  pollingTimer = null
}

function startPolling() {
  if (pollingActive) return
  pollingActive = true
  const generation = pollingGeneration
  const poll = async () => {
    pollingTimer = null
    await loadTasks({ silent: true })
    if (!pollingActive || generation !== pollingGeneration) return
    if (!hasRunningTask.value) {
      pollingActive = false
      await loadUpdateCheck()
      return
    }
    pollingTimer = window.setTimeout(poll, 2000)
  }
  pollingTimer = window.setTimeout(poll, 2000)
}

onMounted(async () => {
  await refreshAll()
  if (hasRunningTask.value) startPolling()
})

onBeforeUnmount(() => {
  taskRequestSeq += 1
  updateCheckRequestSeq += 1
  stopPolling()
})
</script>

<template>
  <div class="update-center-page">
    <section class="update-summary-grid">
      <div class="update-summary-card">
        <span>Current version</span>
        <strong>{{ currentVersion }}</strong>
        <small>{{ statusText }}</small>
      </div>
      <div class="update-summary-card">
        <span>Latest version</span>
        <strong>{{ latestVersion }}</strong>
        <small>{{ latestRelease.proxied ? 'Proxy check' : 'Direct check' }}</small>
      </div>
      <div class="update-summary-card">
        <span>Update execution</span>
        <strong>{{ updateExecutionModeText }}</strong>
        <small>{{ updateExecutionStatus.message || 'Waiting for check' }}</small>
      </div>
    </section>

    <el-alert
      v-if="updateInfo"
      class="update-env-alert"
      :type="updateExecutionSeverityType"
      :closable="false"
      show-icon
      :title="updateExecutionStatus.message || 'Update environment check complete'"
      :description="updateExecutionHint"
    />

    <section class="update-action-panel">
      <div class="update-action-copy">
        <strong>{{ updateAvailable ? `Update available: ${latestVersion}` : 'No update needed' }}</strong>
        <span>Update tasks download the release package and verify its SHA256; a full update backs up, migrates the database and restarts the service automatically.</span>
      </div>
      <div class="update-action-buttons">
        <el-button :icon="Refresh" :loading="checkLoading || taskLoading" @click="refreshAll">Refresh</el-button>
        <el-button :icon="Download" :loading="starting" :disabled="!canDryRun" @click="createTask(true)">
          Download & verify
        </el-button>
        <el-button
          type="primary"
          :icon="VideoPlay"
          :loading="starting"
          :disabled="!canUpgrade"
          @click="createTask(false)"
        >
          Start update
        </el-button>
      </div>
    </section>

    <section class="update-task-layout">
      <div class="update-task-list" v-loading="taskLoading">
        <div class="update-task-list__head">
          <strong>Update tasks</strong>
          <span>{{ taskTotal }} records</span>
        </div>
        <button
          v-for="task in tasks"
          :key="task.id"
          type="button"
          class="update-task-row"
          :class="{ 'is-active': selectedTask?.id === task.id }"
          @click="selectedTaskId = task.id"
        >
          <div>
            <strong>{{ task.target_version || 'Unknown version' }}</strong>
            <span>{{ task.dry_run ? 'Download & verify' : 'Full update' }} · {{ formatTime(task.created_at) }}</span>
          </div>
          <el-tag :type="statusType(task.status)">{{ statusLabel(task.status) }}</el-tag>
        </button>
        <el-empty v-if="!taskLoading && !tasks.length" description="No update tasks yet" />
        <el-pagination
          v-if="taskTotal > taskPageSize"
          class="update-task-pagination"
          small
          background
          layout="prev, pager, next"
          :current-page="taskPage"
          :page-size="taskPageSize"
          :total="taskTotal"
          @current-change="changeTaskPage"
        />
      </div>

      <div class="update-task-detail">
        <template v-if="selectedTask">
          <div class="update-task-detail__head">
            <div>
              <strong>{{ selectedTask.target_version }}</strong>
              <span>{{ selectedTask.message }}</span>
            </div>
            <el-tag :type="statusType(selectedTask.status)">{{ statusLabel(selectedTask.status) }}</el-tag>
          </div>
          <el-progress :percentage="selectedTask.progress || 0" :status="selectedTask.status === 'failed' ? 'exception' : undefined" />
          <div class="update-task-meta">
            <span>Task ID: {{ selectedTask.id }}</span>
            <span>Started: {{ formatTime(selectedTask.started_at) }}</span>
            <span>Finished: {{ formatTime(selectedTask.finished_at) }}</span>
          </div>
          <pre class="update-task-log">{{ selectedTaskLog.join('\n') || 'No logs yet' }}</pre>
        </template>
        <el-empty v-else description="Select or create an update task" />
      </div>
    </section>
  </div>
</template>
