<script setup>
import { computed, ref, watch } from 'vue'
import { Link, Star, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { galleryApi } from '../api/gallery'
import ResponsiveImage from './ResponsiveImage.vue'
import { orientationLabel } from '../constants/orientations'
import { ratingLabel, ratingTagType } from '../constants/ratings'
import { isImageFavorited, setImageFavorited } from '../utils/favorites'
import { safeExternalUrl } from '../utils/urls'

const props = defineProps({
  image: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  shareToken: { type: String, default: '' }
})

const emit = defineEmits(['updated'])
const favoriteLoading = ref(false)
const favorited = ref(false)
// LogosWorld addition (not in upstream MoeGallery): PNG/SVG download picker.
// File lists come from the real brand record (png_files/svg_files).
const downloadFormat = ref('png')
const downloadFiles = computed(() => {
  const files = downloadFormat.value === 'svg'
    ? props.image?.svg_files || []
    : props.image?.png_files || []
  return files
})

const imageAlt = computed(() => props.image?.original_filename || props.image?.filename || 'Image')
const dynamicRangeLabel = computed(() => {
  if (props.image?.dynamic_range === 'hdr') return 'HDR'
  return 'SDR'
})
const bitDepthLabel = computed(() => {
  const value = Number(props.image?.bit_depth || 0)
  return value > 0 ? `${value}-bit` : '-'
})
const colorProfileLabel = computed(() => props.image?.color_profile || '-')
const sourceUrl = computed(() => safeExternalUrl(props.image?.source_url))
const works = computed(() => props.image?.works || [])
const characters = computed(() => props.image?.characters || [])
const displayTitle = computed(() => props.image?.original_filename || works.value[0]?.name || 'Image details')
const displaySubtitle = computed(() => {
  const names = characters.value.map((character) => character?.name).filter(Boolean)
  if (!names.length) return ''
  const visibleNames = names.slice(0, 2).join(' · ')
  return names.length > 2 ? `${visibleNames}  and ${names.length} more characters` : visibleNames
})

watch(() => props.image?.id, (id) => {
  favorited.value = id ? isImageFavorited(id) : false
}, { immediate: true })

async function toggleFavorite() {
  if (!props.image?.id || favoriteLoading.value) {
    return
  }
  favoriteLoading.value = true
  try {
    const nextFavorited = !favorited.value
    const updated = nextFavorited
      ? await galleryApi.favoriteImage(props.image.id)
      : await galleryApi.unfavoriteImage(props.image.id)
    favorited.value = nextFavorited
    setImageFavorited(props.image.id, nextFavorited)
    emit('updated', updated)
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Favorite action failed')
  } finally {
    favoriteLoading.value = false
  }
}
</script>

<template>
  <el-skeleton v-if="loading" :rows="8" animated />
  <div v-else-if="image" class="detail-layout image-detail-view">
    <div class="detail-panel">
      <ResponsiveImage
        :image="image"
        :alt="imageAlt"
        :share-token="shareToken"
        img-class="detail-image"
        variant="preview"
        prefer-hdr
        prefer-animated
      />
    </div>
    <aside class="detail-panel image-detail-meta">
      <h2>{{ displayTitle }}</h2>
      <p v-if="displaySubtitle" class="image-detail-meta__subtitle">{{ displaySubtitle }}</p>
      <div class="chip-row">
        <el-tag>{{ image.width }} x {{ image.height }}</el-tag>
        <el-tag>{{ orientationLabel(image.orientation) }}</el-tag>
        <el-tag type="success">{{ Math.round(image.file_size / 1024) }} KB</el-tag>
        <el-tag :type="ratingTagType(image.rating)">{{ ratingLabel(image.rating) }}</el-tag>
        <el-tag v-if="image.dynamic_range === 'hdr'" type="warning">HDR</el-tag>
        <el-tag v-if="image.is_animated" type="info">Animated</el-tag>
      </div>
      <div v-if="!shareToken || sourceUrl" class="image-detail-actions">
        <el-button v-if="!shareToken" :type="favorited ? 'primary' : 'default'" :icon="Star" :loading="favoriteLoading" @click="toggleFavorite">
          {{ favorited ? 'Saved' : 'Favorites' }}
        </el-button>
        <span v-if="!shareToken" class="muted">Favorites {{ image.favorite_count }}</span>
        <el-button
          v-if="sourceUrl"
          :icon="Link"
          tag="a"
          :href="sourceUrl"
          target="_blank"
          rel="noreferrer"
        >
          Source
        </el-button>
      </div>

      <div v-if="image.png_files?.length || image.svg_files?.length" class="image-detail-download">
        <h3>Download</h3>
        <div class="chip-row">
          <el-button size="small" :type="downloadFormat === 'png' ? 'primary' : 'default'" @click="downloadFormat = 'png'">PNG ({{ image.png_count || 0 }})</el-button>
          <el-button size="small" :type="downloadFormat === 'svg' ? 'primary' : 'default'" @click="downloadFormat = 'svg'">SVG ({{ image.svg_count || 0 }})</el-button>
        </div>
        <ul class="download-list">
          <li v-for="file in downloadFiles" :key="file.file">
            <span class="download-list__name">{{ file.resolution || file.file }}</span>
            <span class="muted">{{ file.size_kb }} KB</span>
            <a class="download-list__link" :href="file.download_url" :download="file.file">Download</a>
          </li>
        </ul>
        <p class="muted download-note">Logos are trademarks of their respective owners; reference use only.</p>
      </div>

      <el-descriptions class="image-detail-facts" :column="2" border>
        <el-descriptions-item label="Author" :span="2">{{ image.artist_name || 'Unknown' }}</el-descriptions-item>
        <el-descriptions-item label="MIME">{{ image.mime_type }}</el-descriptions-item>
        <el-descriptions-item label="Display">{{ dynamicRangeLabel }}</el-descriptions-item>
        <el-descriptions-item label="Bit depth">{{ bitDepthLabel }}</el-descriptions-item>
        <el-descriptions-item label="Colour profile">{{ colorProfileLabel }}</el-descriptions-item>
        <el-descriptions-item label="Uploaded" :span="2">{{ image.created_at ? new Date(image.created_at).toLocaleString('en-US') : 'Unknown' }}</el-descriptions-item>
        <el-descriptions-item label="Views">
          <el-icon><View /></el-icon>
          {{ image.view_count }}
        </el-descriptions-item>
        <el-descriptions-item label="Favorites">
          <el-icon><Star /></el-icon>
          {{ image.favorite_count }}
        </el-descriptions-item>
      </el-descriptions>

      <div class="image-detail-taxonomy">
        <section class="image-detail-taxonomy__group">
          <h3>Works</h3>
          <div class="chip-row">
            <RouterLink v-for="work in works" :key="work.id" :to="`/works/${work.id}`">
              <el-tag effect="dark">{{ work.name }}</el-tag>
            </RouterLink>
            <span v-if="!works.length" class="muted">Not linked</span>
          </div>
        </section>
        <section class="image-detail-taxonomy__group">
          <h3>Characters</h3>
          <div class="chip-row">
            <RouterLink v-for="character in characters" :key="character.id" :to="`/characters/${character.id}`">
              <el-tag type="success">{{ character.name }}</el-tag>
            </RouterLink>
            <span v-if="!characters.length" class="muted">Not linked</span>
          </div>
        </section>
        <section class="image-detail-taxonomy__group">
          <h3>Rating</h3>
          <div class="chip-row">
            <el-tag :type="ratingTagType(image.rating)">{{ ratingLabel(image.rating) }}</el-tag>
          </div>
        </section>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.image-detail-download { margin: 16px 0; }
.image-detail-download h3 { font-size: 15px; margin: 0 0 8px; }
.download-list { list-style: none; margin: 10px 0 0; padding: 0; max-height: 220px; overflow-y: auto; }
.download-list li { display: flex; align-items: center; gap: 10px; padding: 6px 2px; border-bottom: 1px solid var(--line, rgba(128,128,128,.25)); font-size: 13px; }
.download-list__name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.download-list__link { color: var(--accent-2, #6f87ff); }
.download-note { font-size: 12px; margin-top: 8px; }
</style>
