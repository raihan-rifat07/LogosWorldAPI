<script setup>
import { computed, onMounted, ref } from 'vue'
import { Delete, DocumentCopy, EditPen, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { mediaUrl } from '../../api/client'
import { galleryApi } from '../../api/gallery'
import { sharePageUrl } from '../../utils/shareFormats'

const shares = ref([])
const loading = ref(false)
const editVisible = ref(false)
const editSaving = ref(false)
const editingShare = ref(null)
const editTitle = ref('')
const editExpiresInHours = ref(0)
const previewVisible = ref(false)
const previewShare = ref(null)
const previewPage = ref(1)
const previewPageSize = 12

const expiryOptions = [
  { label: 'Never expires', value: 0 },
  { label: '1 day', value: 24 },
  { label: '7 days', value: 168 },
  { label: '30 days', value: 720 }
]

const previewImages = computed(() => {
  const images = previewShare.value?.images || []
  const start = (previewPage.value - 1) * previewPageSize
  return images.slice(start, start + previewPageSize)
})

function linkFor(share) {
  return sharePageUrl(share.token)
}

function displayTitle(share) {
  return /^\d+ images shared$/.test(share.title) ? 'Image share' : share.title
}

function isExpired(share) {
  if (!share.expires_at) return false
  const expiresAt = new Date(share.expires_at).getTime()
  return Number.isFinite(expiresAt) && expiresAt <= Date.now()
}

function isUsable(share) {
  return share.is_active && !isExpired(share)
}

function statusLabel(share) {
  return isUsable(share) ? 'Active' : share.is_active ? 'Expired' : 'Revoked'
}

function statusType(share) {
  return isUsable(share) ? 'success' : share.is_active ? 'warning' : 'info'
}

function expiryLabel(share) {
  if (!share.expires_at) return 'Never expires'
  const label = new Date(share.expires_at).toLocaleString('en-US')
  return isExpired(share) ? `Expired on ${label}` : `Valid until ${label}`
}

function expiryValueForEdit(share) {
  if (!share.expires_at) return 0
  const hoursLeft = Math.max(0, Math.ceil((new Date(share.expires_at).getTime() - Date.now()) / 3_600_000))
  if (hoursLeft <= 24) return 24
  if (hoursLeft <= 168) return 168
  if (hoursLeft <= 720) return 720
  return 0
}

async function copy(share) {
  try {
    await navigator.clipboard.writeText(linkFor(share))
    ElMessage.success('Share link copied')
  } catch {
    ElMessage.error('Copy failed, please copy manually')
  }
}

async function load() {
  loading.value = true
  try {
    const data = await galleryApi.shares({ page_size: 100 })
    shares.value = data.items
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to load share records')
  } finally {
    loading.value = false
  }
}

function openEdit(share) {
  editingShare.value = share
  editTitle.value = displayTitle(share)
  editExpiresInHours.value = expiryValueForEdit(share)
  editVisible.value = true
}

function openPreview(share) {
  previewShare.value = share
  previewPage.value = 1
  previewVisible.value = true
}

async function saveEdit() {
  if (!editingShare.value) return
  const title = editTitle.value.trim()
  if (!title) {
    ElMessage.warning('Please enter a share title')
    return
  }
  editSaving.value = true
  try {
    await galleryApi.updateShare(editingShare.value.id, {
      title,
      expires_in_hours: editExpiresInHours.value || null
    })
    ElMessage.success('Share updated')
    editVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to update share')
  } finally {
    editSaving.value = false
  }
}

async function revoke(share) {
  const confirmed = await ElMessageBox.confirm(
    `Revoke the share link for “${displayTitle(share)}”? Copied pages and embed codes will stop working immediately.`,
    'Confirm revoke share',
    { type: 'warning' }
  ).then(() => true).catch(() => false)
  if (!confirmed) return
  try {
    await galleryApi.revokeShare(share.id)
    ElMessage.success('SharesRevoked')
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to revoke share')
  }
}

onMounted(load)
</script>

<template>
  <div class="share-manage-page">
    <section class="share-manage-hero">
      <div>
        <p class="share-manage-eyebrow">SHARE CONTROL</p>
        <h2>Share management</h2>
        <p class="muted">Manage created shares in one place: copy links, edit titles and expiry, or revoke access at any time.</p>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="load">Refresh</el-button>
    </section>

    <div v-loading="loading" class="share-manage-content">
      <el-empty v-if="!loading && !shares.length" description="No shares created yet" />
      <div v-else class="share-manage-grid">
        <article
          v-for="share in shares"
          :key="share.id"
          class="share-manage-card"
          :class="{ 'is-inactive': !isUsable(share) }"
        >
          <header class="share-manage-card__header">
            <div>
              <p class="share-manage-card__label">Share link</p>
              <h3 :title="displayTitle(share)">{{ displayTitle(share) }}</h3>
            </div>
            <el-tag round :type="statusType(share)">{{ statusLabel(share) }}</el-tag>
          </header>

          <dl class="share-manage-card__meta">
            <div>
              <dt>Created</dt>
              <dd>{{ new Date(share.created_at).toLocaleString('en-US') }}</dd>
            </div>
            <div>
              <dt>Expires</dt>
              <dd>{{ expiryLabel(share) }}</dd>
            </div>
          </dl>

          <button
            class="share-manage-preview"
            type="button"
            :aria-label="`View images in “${displayTitle(share)}”`"
            @click="openPreview(share)"
          >
            <img
              v-for="image in share.images.slice(0, 4)"
              :key="image.id"
              :src="mediaUrl(image, 'thumbnail')"
              :alt="image.original_filename || 'Share image'"
              loading="lazy"
            />
            <span>View included images</span>
          </button>

          <div class="share-manage-card__actions">
            <el-button :icon="DocumentCopy" :disabled="!isUsable(share)" @click="copy(share)">Copy</el-button>
            <el-button type="danger" plain :icon="Delete" :disabled="!share.is_active" @click="revoke(share)">Revoke</el-button>
            <el-button :icon="EditPen" :disabled="!share.is_active" @click="openEdit(share)">Edit</el-button>
          </div>
        </article>
      </div>
    </div>

    <el-dialog v-model="editVisible" title="Edit share" width="420px" destroy-on-close>
      <el-form label-position="top" @submit.prevent="saveEdit">
        <el-form-item label="Share title">
          <el-input v-model="editTitle" maxlength="255" show-word-limit />
        </el-form-item>
        <el-form-item label="Expires">
          <el-select v-model="editExpiresInHours" style="width: 100%">
            <el-option v-for="option in expiryOptions" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
        </el-form-item>
        <p class="share-manage-edit-hint">After saving, the expiry is recalculated from now; set it to never expire to remove the expiry.</p>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="editSaving" @click="saveEdit">Save changes</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="previewVisible"
      class="share-manage-detail-dialog"
      :title="previewShare ? displayTitle(previewShare) : 'Share image'"
      width="min(860px, calc(100vw - 32px))"
      destroy-on-close
    >
      <p class="share-manage-detail-hint">These are the images in this share; click a thumbnail to open the image details.</p>
      <div class="share-manage-detail-grid">
        <a
          v-for="image in previewImages"
          :key="image.id"
          :href="`/images/${image.id}`"
          target="_blank"
          rel="noreferrer"
          :title="image.original_filename || image.filename || 'Open image details'"
        >
          <img :src="mediaUrl(image, 'preview')" :alt="image.original_filename || 'Share image'" loading="lazy" />
        </a>
      </div>
      <el-pagination
        v-if="(previewShare?.images?.length || 0) > previewPageSize"
        v-model:current-page="previewPage"
        class="share-manage-detail-pagination"
        background
        layout="prev, pager, next"
        :page-size="previewPageSize"
        :total="previewShare?.images?.length || 0"
      />
    </el-dialog>
  </div>
</template>
