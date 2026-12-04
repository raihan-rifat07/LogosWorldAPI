<script setup>
import '../styles/admin-features.css'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Check, Coin, Lock, User } from '@element-plus/icons-vue'
import { galleryApi } from '../api/gallery'
import { clearInstallStatusCache } from '../router'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const checking = ref(false)
const status = ref(null)
const installToken = ref('')
const form = reactive({
  database_type: 'sqlite',
  mysql_host: '127.0.0.1',
  mysql_port: 3306,
  mysql_database: 'anime_gallery',
  mysql_username: 'anime_gallery',
  mysql_password: '',
  admin_username: 'admin',
  admin_password: ''
})

const isInstalled = computed(() => Boolean(status.value?.installed))
const isPreviewMode = computed(() => route.query.preview === '1')
const canOpenInstallForm = computed(() => isPreviewMode.value || Boolean(installToken.value))

function consumeInstallToken() {
  const fragment = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  const token = fragment.get('token')?.trim() || ''
  if (!token) return
  installToken.value = token
  window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}`)
}

async function loadStatus() {
  checking.value = true
  try {
    status.value = await galleryApi.installStatus()
    if (status.value.installed && !isPreviewMode.value) {
      await router.replace('/login')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to read install status')
  } finally {
    checking.value = false
  }
}

function buildPayload() {
  const payload = {
    database_type: form.database_type,
    admin_username: form.admin_username.trim(),
    admin_password: form.admin_password
  }
  if (form.database_type === 'sqlite') {
    payload.sqlite_path = null
  } else {
    payload.mysql_host = form.mysql_host.trim()
    payload.mysql_port = Number(form.mysql_port)
    payload.mysql_database = form.mysql_database.trim()
    payload.mysql_username = form.mysql_username.trim()
    payload.mysql_password = form.mysql_password
  }
  return payload
}

function delay(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds))
}

async function waitForManagedRestart() {
  for (let attempt = 0; attempt < 45; attempt += 1) {
    await delay(1000)
    try {
      const nextStatus = await galleryApi.installStatus()
      if (nextStatus.installed && !nextStatus.restart_required) {
        clearInstallStatusCache()
        await router.replace('/login')
        return true
      }
    } catch {
      // A short connection failure is expected while the launcher restarts FastAPI.
    }
  }
  return false
}

async function submit() {
  if (isPreviewMode.value) {
    ElMessage.info('Preview mode is on — initialization will not run')
    return
  }
  if (isInstalled.value) return
  if (!installToken.value) {
    ElMessage.warning('Please use the first-time install link provided by the installer')
    return
  }
  if (!form.admin_username.trim() || !form.admin_password) {
    ElMessage.warning('Please enter the admin username and password')
    return
  }
  if (form.admin_password.length < 12) {
    ElMessage.warning('The admin password must be at least 12 characters')
    return
  }
  if (form.admin_password.trim().toLowerCase() === form.admin_username.trim().toLowerCase()) {
    ElMessage.warning('The admin password cannot match the username')
    return
  }
  loading.value = true
  try {
    const result = await galleryApi.install(buildPayload(), installToken.value)
    if (result.restart_required) {
      ElMessage.success('Initialization complete, the service is restarting automatically')
      if (!await waitForManagedRestart()) {
        ElMessage.warning('The service has not recovered yet, please refresh later; non-standard startup methods need a manual restart')
      }
    } else {
      ElMessage.success('Initialization complete')
      clearInstallStatusCache()
      await router.replace('/login')
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Initialization failed')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  consumeInstallToken()
  loadStatus()
})
</script>

<template>
  <main class="install-page" v-loading="checking">
    <section class="install-panel">
      <div class="install-panel__head">
        <span class="hero-eyebrow">Install</span>
        <h1>First-time setup</h1>
      </div>

      <div v-if="!canOpenInstallForm && !isInstalled" class="install-token-required">
        <el-icon><Lock /></el-icon>
        <strong>First-time install link required</strong>
        <span>Please open this page with the dedicated link from the installer.</span>
      </div>

      <el-form v-else label-position="top" @submit.prevent>
        <section class="install-section">
          <div class="install-section__title">
            <el-icon><Coin /></el-icon>
            <strong>Database</strong>
          </div>
          <el-radio-group v-model="form.database_type" class="install-database-tabs">
            <el-radio-button label="mysql">MySQL</el-radio-button>
            <el-radio-button label="sqlite">SQLite</el-radio-button>
          </el-radio-group>
          <div v-if="form.database_type === 'mysql'" class="install-form-grid">
            <el-form-item label="Host">
              <el-input v-model="form.mysql_host" />
            </el-form-item>
            <el-form-item label="Port">
              <el-input-number v-model="form.mysql_port" :min="1" :max="65535" controls-position="right" />
            </el-form-item>
            <el-form-item label="Database name">
              <el-input v-model="form.mysql_database" />
            </el-form-item>
            <el-form-item label="Username">
              <el-input v-model="form.mysql_username" />
            </el-form-item>
            <el-form-item class="install-form-grid__wide" label="Database password">
              <el-input v-model="form.mysql_password" type="password" show-password />
            </el-form-item>
          </div>
          <div v-else class="install-sqlite-note">
            <strong>SQLite</strong>
            <span>The database file is saved automatically to the backend default location — no need to choose a path.</span>
          </div>
          <div class="install-sqlite-note">
            <strong>Storage location</strong>
            <span>Image files are saved automatically to the storage directory under the project root — no need to choose a path.</span>
          </div>
        </section>

        <section class="install-section">
          <div class="install-section__title">
            <el-icon><User /></el-icon>
            <strong>Administrator</strong>
          </div>
          <div class="install-form-grid">
            <el-form-item label="Username">
              <el-input v-model="form.admin_username" autocomplete="username" />
            </el-form-item>
            <el-form-item label="Password">
              <el-input
                v-model="form.admin_password"
                type="password"
                show-password
                minlength="12"
                maxlength="128"
                autocomplete="new-password"
              />
            </el-form-item>
          </div>
        </section>

        <el-button
          type="primary"
          size="large"
          :icon="Check"
          :loading="loading"
          :disabled="isPreviewMode"
          class="install-submit"
          @click="submit"
        >
          {{ isPreviewMode ? 'Preview mode' : 'Start initialization' }}
        </el-button>
      </el-form>
    </section>
  </main>
</template>
