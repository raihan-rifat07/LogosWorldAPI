<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { galleryApi } from '../api/gallery'
import { imageShareCode, sharePageUrl } from '../utils/shareFormats'

const props = defineProps({
  images: { type: Array, default: () => [] }
})

const emit = defineEmits(['close', 'created'])
const activeTab = ref('links')
const format = ref('url')
const title = ref(defaultTitle(props.images))
const expiresInHours = ref(0)
const creating = ref(false)
const share = ref(null)

const expiryOptions = [
  { label: 'Never expires', value: 0 },
  { label: '1 day', value: 24 },
  { label: '7 days', value: 24 * 7 },
  { label: '30 days', value: 24 * 30 }
]

const containsRestrictedImage = computed(() => props.images.some((image) => !image.is_public || image.rating === 'hidden'))
const ordinaryCode = computed(() => imageShareCode(props.images, format.value))
const authorizedCode = computed(() => (
  share.value ? imageShareCode(props.images, format.value, share.value.token) : ''
))
const albumUrl = computed(() => (share.value ? sharePageUrl(share.value.token) : ''))
const shareExpiryLabel = computed(() => {
  if (!share.value) return ''
  return share.value.expires_at
    ? `Valid until ${new Date(share.value.expires_at).toLocaleString('en-US')}`
    : 'Never expires'
})

function defaultTitle(images) {
  return 'Image share'
}

async function copy(value, message = 'Copied') {
  if (!value) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = value
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }
    ElMessage.success(message)
  } catch {
    ElMessage.error('Copy failed, please copy manually')
  }
}

async function copyOrdinaryCode() {
  if (containsRestrictedImage.value) {
    ElMessage.warning('The selection contains non-public or hidden images — use an album share link instead')
    return
  }
  await copy(ordinaryCode.value, format.value === 'url' ? 'Link copied' : 'Code copied')
}

async function createAlbumShare() {
  if (creating.value || !props.images.length) return
  creating.value = true
  try {
    share.value = await galleryApi.createShare({
      image_ids: props.images.map((image) => image.id),
      title: title.value.trim() || undefined,
      expires_in_hours: expiresInHours.value || undefined
    })
    emit('created', share.value)
    ElMessage.success('Album share link created')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to create share link')
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <el-dialog title="Share image" :model-value="true" width="760px" destroy-on-close @close="emit('close')">
    <p class="muted share-dialog-summary">Selected {{ images.length }} images. Image-hosting formats use the original direct link; album sharing uses a revocable standalone access link.</p>

    <el-tabs v-model="activeTab">
      <el-tab-pane label="Image-hosting links" name="links">
        <el-alert
          v-if="containsRestrictedImage"
          type="warning"
          :closable="false"
          title="The selection contains non-public or hidden images; use “Album share” to generate an authorized external link."
          show-icon
        />
        <el-radio-group v-model="format" class="share-format-selector">
          <el-radio-button label="url">URL</el-radio-button>
          <el-radio-button label="markdown">Markdown</el-radio-button>
          <el-radio-button label="bbcode">Forum BBCode</el-radio-button>
        </el-radio-group>
        <p class="muted share-copy-hint">Click the content below to copy it.</p>
        <el-input
          class="share-code share-copy-field"
          type="textarea"
          :rows="8"
          readonly
          title="Click to copy"
          :model-value="ordinaryCode"
          @click="copyOrdinaryCode"
        />
      </el-tab-pane>

      <el-tab-pane label="Album share" name="album">
        <el-form label-width="84px" @submit.prevent>
          <el-form-item label="Share title">
            <el-input v-model="title" maxlength="255" show-word-limit />
          </el-form-item>
          <el-form-item label="Expires">
            <el-select v-model="expiresInHours" style="width: 180px">
              <el-option v-for="option in expiryOptions" :key="option.label" :label="option.label" :value="option.value" />
            </el-select>
          </el-form-item>
        </el-form>
        <p class="muted">A single image creates a single-image share page; multiple images create an album page in the current selection order. Once expired or revoked, the page and its authorized embed links stop working immediately.</p>
        <div v-if="share" class="share-generated-result">
          <p class="muted share-copy-hint">{{ shareExpiryLabel }}, click the link or embed code to copy it.</p>
          <el-input
            class="share-copy-field"
            readonly
            title="Click to copy the album link"
            :model-value="albumUrl"
            @click="copy(albumUrl, 'Album link copied')"
          />
          <el-radio-group v-model="format" class="share-format-selector">
            <el-radio-button label="url">URL</el-radio-button>
            <el-radio-button label="markdown">Markdown</el-radio-button>
            <el-radio-button label="bbcode">Forum BBCode</el-radio-button>
          </el-radio-group>
          <el-input
            class="share-code share-copy-field"
            type="textarea"
            :rows="7"
            readonly
            title="Click to copy the embed code"
            :model-value="authorizedCode"
            @click="copy(authorizedCode, 'Authorized embed code copied')"
          />
          <div class="share-dialog-actions">
            <el-button type="primary" tag="a" :href="albumUrl" target="_blank" rel="noreferrer">Open share page</el-button>
          </div>
        </div>
        <div v-else class="share-dialog-actions">
          <el-button type="primary" :loading="creating" @click="createAlbumShare">Create album share link</el-button>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>
