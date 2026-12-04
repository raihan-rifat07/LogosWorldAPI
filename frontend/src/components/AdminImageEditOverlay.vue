<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Close } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { galleryApi } from '../api/gallery'
import { mediaUrl } from '../api/client'
import { orientationLabel } from '../constants/orientations'
import { ratingLabel, ratingOptions, ratingTagType } from '../constants/ratings'
import ResponsiveImage from './ResponsiveImage.vue'

const props = defineProps({
  image: { type: Object, required: true }
})

const emit = defineEmits(['close', 'saved'])

const saving = ref(false)
const form = reactive({
  original_filename: '',
  artist_name: '',
  source_url: '',
  rating: 'safe',
  is_public: true,
  favorite_count: 0
})

let previousHtmlOverflow = ''
let previousBodyOverflow = ''

const title = computed(() => props.image?.original_filename || props.image?.filename || 'Image')
const dimensions = computed(() => (
  props.image?.width && props.image?.height ? `${props.image.width} x ${props.image.height}` : '-'
))
const fileSize = computed(() => (
  typeof props.image?.file_size === 'number' ? `${Math.round(props.image.file_size / 1024)} KB` : '-'
))
const mimeType = computed(() => props.image?.mime_type || '-')
const dynamicRangeLabel = computed(() => (props.image?.dynamic_range === 'hdr' ? 'HDR' : 'SDR'))
const bitDepthLabel = computed(() => {
  const value = Number(props.image?.bit_depth || 0)
  return value > 0 ? `${value}-bit` : '-'
})
const colorProfileLabel = computed(() => props.image?.color_profile || '-')
const uploadedAt = computed(() => (props.image?.created_at ? new Date(props.image.created_at).toLocaleString('en-US') : '-'))
const originalExtension = computed(() => getFilenameExtension(props.image?.original_filename || props.image?.filename || ''))
const directMediaUrl = computed(() => {
  const path = mediaUrl(props.image, 'original')
  return path ? new URL(path, window.location.origin).href : ''
})

function getFilenameExtension(filename) {
  const clean = (filename || '').trim()
  const dotIndex = clean.lastIndexOf('.')
  return dotIndex > 0 && dotIndex < clean.length - 1 ? clean.slice(dotIndex).toLowerCase() : ''
}

function syncForm() {
  const image = props.image
  if (!image) {
    return
  }
  Object.assign(form, {
    original_filename: image.original_filename || '',
    artist_name: image.artist_name || '',
    source_url: image.source_url || '',
    rating: image.rating || 'safe',
    is_public: image.is_public ?? true,
    favorite_count: image.favorite_count ?? 0
  })
}

function close() {
  if (!saving.value) {
    emit('close')
  }
}

function payload() {
  return {
    original_filename: form.original_filename,
    artist_name: form.artist_name,
    source_url: form.source_url,
    rating: form.rating,
    is_public: form.is_public,
    favorite_count: form.favorite_count
  }
}

function validateFilename() {
  const filename = form.original_filename.trim()
  if (!filename) {
    return true
  }
  const nextExtension = getFilenameExtension(filename)
  if (originalExtension.value && nextExtension !== originalExtension.value) {
    ElMessage.warning(`The file extension must stay ${originalExtension.value}`)
    return false
  }
  if (!originalExtension.value && nextExtension) {
    ElMessage.warning('The original file has no extension, so one cannot be added')
    return false
  }
  return true
}

async function copyDirectMediaUrl() {
  if (!directMediaUrl.value) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(directMediaUrl.value)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = directMediaUrl.value
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }
    ElMessage.success('Direct link copied')
  } catch {
    ElMessage.error('Copy failed, please copy manually')
  }
}

async function save() {
  if (!props.image?.id) {
    return
  }
  if (!validateFilename()) {
    return
  }
  saving.value = true
  try {
    const updated = await galleryApi.updateImage(props.image.id, payload())
    ElMessage.success('Saved')
    emit('saved', updated)
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Save failed')
  } finally {
    saving.value = false
  }
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    close()
  }
}

function lockScroll() {
  previousHtmlOverflow = document.documentElement.style.overflow
  previousBodyOverflow = document.body.style.overflow
  document.documentElement.style.overflow = 'hidden'
  document.body.style.overflow = 'hidden'
}

function restoreScroll() {
  document.documentElement.style.overflow = previousHtmlOverflow
  document.body.style.overflow = previousBodyOverflow
}

watch(() => props.image, syncForm, { immediate: true })

onMounted(() => {
  lockScroll()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  restoreScroll()
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div class="image-detail-overlay" @click.self="close">
      <div class="image-detail-overlay__panel admin-image-edit-overlay-panel" @click.stop>
        <el-button class="image-detail-overlay__close" circle :icon="Close" aria-label="Close" @click="close" />

        <div class="detail-layout admin-image-edit-view">
          <div class="detail-panel admin-image-edit-preview">
            <ResponsiveImage
              :image="image"
              :alt="title"
              img-class="detail-image"
              variant="preview"
              prefer-hdr
              prefer-animated
            />
          </div>

          <aside class="detail-panel image-detail-meta admin-image-edit-meta">
            <h2>{{ title }}</h2>
            <div class="chip-row">
              <el-tag>{{ dimensions }}</el-tag>
              <el-tag>{{ orientationLabel(image.orientation) }}</el-tag>
              <el-tag type="success">{{ fileSize }}</el-tag>
              <el-tag :type="ratingTagType(form.rating)">{{ ratingLabel(form.rating) }}</el-tag>
              <el-tag v-if="image.dynamic_range === 'hdr'" type="warning">HDR</el-tag>
              <el-tag v-if="image.is_animated" type="info">Animated</el-tag>
            </div>

            <el-descriptions :column="1" border class="admin-image-edit-facts">
              <el-descriptions-item label="MIME">{{ mimeType }}</el-descriptions-item>
              <el-descriptions-item label="Display">{{ dynamicRangeLabel }}</el-descriptions-item>
              <el-descriptions-item label="Bit depth">{{ bitDepthLabel }}</el-descriptions-item>
              <el-descriptions-item label="Colour profile">{{ colorProfileLabel }}</el-descriptions-item>
              <el-descriptions-item label="Uploaded">{{ uploadedAt }}</el-descriptions-item>
            </el-descriptions>

            <el-form class="admin-image-edit-form" label-width="76px" :model="form">
              <el-form-item label="File name">
                <el-input v-model="form.original_filename" :placeholder="originalExtension ? `Keep the ${originalExtension} extension` : 'Adding an extension is not allowed'" />
              </el-form-item>
              <el-form-item label="Author">
                <el-input v-model="form.artist_name" />
              </el-form-item>
              <el-form-item label="Source">
                <el-input v-model="form.source_url" />
              </el-form-item>
              <el-form-item label="Direct link">
                <el-input
                  class="admin-image-edit-direct-url"
                  readonly
                  title="Click to copy the direct link"
                  :model-value="directMediaUrl"
                  @click="copyDirectMediaUrl"
                />
              </el-form-item>
              <el-form-item label="Rating">
                <el-radio-group v-model="form.rating">
                  <el-radio-button v-for="option in ratingOptions" :key="option.value" :label="option.value">
                    {{ option.label }}
                  </el-radio-button>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="Favorites">
                <el-input-number v-model="form.favorite_count" :min="0" />
              </el-form-item>
              <el-form-item label="Public">
                <el-switch v-model="form.is_public" active-text="Public" inactive-text="Hidden" />
              </el-form-item>
            </el-form>

            <div class="admin-image-edit-actions">
              <el-button @click="close">Cancel</el-button>
              <el-button type="primary" :loading="saving" @click="save">Save</el-button>
            </div>
          </aside>
        </div>
      </div>
    </div>
  </Teleport>
</template>
