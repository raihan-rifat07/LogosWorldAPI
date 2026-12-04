<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Picture, Setting, View } from '@element-plus/icons-vue'
import { mediaUrl } from '../../api/client'
import { galleryApi } from '../../api/gallery'
import { adminApi } from '../../api/admin'

const stats = ref(null)
const recentImages = ref([])
const loading = ref(false)
const loadError = ref('')
const dashboardRef = ref(null)
const recentImagePageSize = ref(12)
let recentImageRequestSequence = 0
let dashboardResizeObserver = null
let dashboardResizeTimer = null

function imageTitle(image) {
  return image.original_filename || image.filename || 'Image'
}

function uploadedDate(image) {
  if (!image.created_at) return ''
  const date = new Date(image.created_at)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString()
}

function formatBytes(value) {
  const size = Number(value || 0)
  if (size >= 1024 * 1024 * 1024) return `${(size / 1024 / 1024 / 1024).toFixed(2)} GB`
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${size} B`
}

function formatUptime(seconds) {
  const total = Number(seconds || 0)
  if (!total) return '-'
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${minutes}m`
  return `${minutes}m`
}

function formatUpstreamTime(value) {
  if (!value) return '-'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString('en-US')
}

function targetRecentImagePageSize() {
  const dashboardWidth = dashboardRef.value?.clientWidth || 0
  if (!dashboardWidth || typeof window === 'undefined') return 12
  if (window.innerWidth <= 760) return 4
  const minimumCardWidth = window.innerWidth <= 1100 ? 136 : 148
  const columnCount = Math.max(2, Math.floor((dashboardWidth + 16) / (minimumCardWidth + 16)))
  return Math.min(100, columnCount * 2)
}

async function loadRecentImages({ showError = true } = {}) {
  const requestSequence = ++recentImageRequestSequence
  try {
    const data = await galleryApi.images({
      page: 1,
      page_size: recentImagePageSize.value,
      sort: 'latest'
    })
    if (requestSequence === recentImageRequestSequence) recentImages.value = data.items || []
    return true
  } catch (error) {
    if (showError && requestSequence === recentImageRequestSequence) {
      loadError.value = 'Failed to load recent uploads, please refresh and try again'
      ElMessage.error(error?.response?.data?.detail || loadError.value)
    }
    return false
  }
}

function refreshRecentImagesForLayout() {
  if (typeof window === 'undefined') return
  if (dashboardResizeTimer !== null) window.clearTimeout(dashboardResizeTimer)
  dashboardResizeTimer = window.setTimeout(() => {
    dashboardResizeTimer = null
    const nextPageSize = targetRecentImagePageSize()
    if (nextPageSize === recentImagePageSize.value) return
    recentImagePageSize.value = nextPageSize
    void loadRecentImages({ showError: false })
  }, 120)
}

onMounted(async () => {
  await nextTick()
  recentImagePageSize.value = targetRecentImagePageSize()
  loading.value = true
  loadError.value = ''
  const [statsResult, recentImagesResult] = await Promise.allSettled([
    adminApi.stats(),
    loadRecentImages({ showError: false })
  ])
  if (statsResult.status === 'fulfilled') stats.value = statsResult.value
  const failures = [statsResult, recentImagesResult].filter(
    (result) => result.status === 'rejected' || result.value === false
  )
  if (failures.length) {
    loadError.value = 'Some dashboard data failed to load, please refresh and try again'
    ElMessage.error(failures[0].reason?.response?.data?.detail || loadError.value)
  }
  loading.value = false

  if (typeof ResizeObserver === 'function') {
    dashboardResizeObserver = new ResizeObserver(refreshRecentImagesForLayout)
    dashboardResizeObserver.observe(dashboardRef.value)
  } else {
    window.addEventListener('resize', refreshRecentImagesForLayout)
  }
})

onBeforeUnmount(() => {
  dashboardResizeObserver?.disconnect()
  dashboardResizeObserver = null
  if (dashboardResizeTimer !== null) window.clearTimeout(dashboardResizeTimer)
  window.removeEventListener('resize', refreshRecentImagesForLayout)
})
</script>

<template>
  <div ref="dashboardRef" v-loading="loading" class="admin-dashboard">
    <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" />
    <section class="admin-dashboard__section">
      <div class="admin-dashboard__section-title">
        <h3>Quick actions</h3>
      </div>
      <div class="admin-quick-grid">
        <RouterLink class="admin-quick-card" to="/admin/images">
          <el-icon><Picture /></el-icon>
          <strong>Brand management</strong>
          <span class="muted">View brands, hide brands, refresh the brand cache</span>
        </RouterLink>
        <RouterLink class="admin-quick-card" to="/admin/settings">
          <el-icon><Setting /></el-icon>
          <strong>Settings</strong>
          <span class="muted">Featured order, cache cleanup, change password</span>
        </RouterLink>
        <RouterLink class="admin-quick-card" to="/">
          <el-icon><View /></el-icon>
          <strong>View site</strong>
          <span class="muted">Open the LogosWorld site to browse brands</span>
        </RouterLink>
      </div>
    </section>
    <section v-if="stats" class="admin-dashboard__section">
      <div class="admin-dashboard__section-title">
        <h3>Statistics</h3>
      </div>
      <div class="stats-grid">
        <div class="stat-card">
          <span class="muted">Cached brands</span>
          <strong>{{ stats.cached_brands ?? '-' }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Indexed brands</span>
          <strong>{{ stats.indexed_brands ?? '-' }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">File cache</span>
          <strong>{{ stats.file_cache?.count ?? '-' }} files</strong>
        </div>
        <div class="stat-card">
          <span class="muted">File cache size</span>
          <strong>{{ formatBytes(stats.file_cache?.bytes) }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Upstream status</span>
          <strong>{{ stats.last_upstream?.ok ? 'OK' : 'Failed' }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Last upstream check</span>
          <strong>{{ formatUpstreamTime(stats.last_upstream?.at) }}</strong>
        </div>
        <div v-if="stats.last_upstream?.error" class="stat-card">
          <span class="muted">Upstream error</span>
          <strong>{{ stats.last_upstream.error }}</strong>
        </div>
        <div class="stat-card">
          <span class="muted">Uptime</span>
          <strong>{{ formatUptime(stats.uptime_s) }}</strong>
        </div>
        <div v-if="stats.version" class="stat-card">
          <span class="muted">Version</span>
          <strong>{{ stats.version }}</strong>
        </div>
      </div>
    </section>
    <section v-if="recentImages.length" class="admin-dashboard__section admin-recent-strip">
      <div class="admin-dashboard__section-title">
        <h3>Recent brands</h3>
        <RouterLink class="admin-link-button" to="/admin/images">Go to brand management</RouterLink>
      </div>
      <div class="admin-recent-strip__rail">
        <RouterLink
          v-for="image in recentImages"
          :key="image.id"
          class="admin-recent-strip__item"
          to="/admin/images"
        >
          <img
            :src="mediaUrl(image, 'thumbnail')"
            :alt="imageTitle(image)"
          />
          <span class="admin-recent-strip__shade"></span>
          <span class="admin-recent-strip__meta">
            <strong>{{ imageTitle(image) }}</strong>
            <span v-if="uploadedDate(image)">
              <em>{{ uploadedDate(image) }}</em>
            </span>
          </span>
        </RouterLink>
      </div>
    </section>
  </div>
</template>
