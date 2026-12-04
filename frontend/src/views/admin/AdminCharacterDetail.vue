<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Edit, UploadFilled } from '@element-plus/icons-vue'
import { galleryApi } from '../../api/gallery'
import ImageMasonry from '../../components/ImageMasonry.vue'
import ResponsiveImage from '../../components/ResponsiveImage.vue'
import { imageUploadAccept } from '../../constants/uploadFormats'

const route = useRoute()
const router = useRouter()
const character = ref(null)
const images = ref([])
const imageTotal = ref(0)
const imagePage = ref(1)
const imagePageSize = 24
const pageLoading = ref(false)
const imageLoading = ref(false)
const uploading = ref(false)
const characterDialog = ref(false)
const characterSaving = ref(false)
const uploadFiles = ref([])
const uploadForm = reactive({
  rating: 'safe',
  is_public: true,
  source_url: '',
  artist_name: ''
})
const characterForm = reactive({
  name: '',
  original_name: '',
  aliases: '',
  description: ''
})

const characterId = computed(() => Number(route.params.id))
const sourceWorkId = computed(() => {
  const value = Number(route.query.fromWork)
  return Number.isFinite(value) && value > 0 ? value : null
})
const backButtonLabel = computed(() => (sourceWorkId.value ? 'Back to work management' : 'Back to character management'))
const backTarget = computed(() => (sourceWorkId.value ? `/admin/works/${sourceWorkId.value}` : '/admin/characters'))
let characterRequestSeq = 0
let imageRequestSeq = 0

async function loadCharacter() {
  const seq = ++characterRequestSeq
  const requestedCharacterId = characterId.value
  pageLoading.value = true
  try {
    const data = await galleryApi.character(requestedCharacterId)
    if (seq !== characterRequestSeq) return
    character.value = data
    imageTotal.value = character.value.image_count || 0
  } catch (error) {
    if (seq === characterRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load character details')
  } finally {
    if (seq === characterRequestSeq) pageLoading.value = false
  }
}

async function loadImages() {
  const seq = ++imageRequestSeq
  const requestedCharacterId = characterId.value
  const requestedPage = imagePage.value
  imageLoading.value = true
  try {
    const data = await galleryApi.images({
      page: requestedPage,
      page_size: imagePageSize,
      public_only: false,
      character_id: requestedCharacterId
    })
    if (seq !== imageRequestSeq) return
    images.value = data.items
    imageTotal.value = data.total
  } catch (error) {
    if (seq === imageRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load character images')
  } finally {
    if (seq === imageRequestSeq) imageLoading.value = false
  }
}

function changeImagePage(nextPage) {
  imagePage.value = nextPage
  loadImages()
}

function openEditCharacter() {
  if (!character.value) return
  Object.assign(characterForm, {
    name: character.value.name || '',
    original_name: character.value.original_name || '',
    aliases: character.value.aliases || '',
    description: character.value.description || ''
  })
  characterDialog.value = true
}

async function saveCharacter() {
  if (!characterForm.name.trim()) {
    ElMessage.warning('Please enter a character name')
    return
  }
  characterSaving.value = true
  try {
    await galleryApi.updateCharacter(characterId.value, {
      name: characterForm.name.trim(),
      original_name: characterForm.original_name,
      aliases: characterForm.aliases,
      description: characterForm.description
    })
    characterDialog.value = false
    ElMessage.success('Character details saved')
    await loadCharacter()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Save characterFailed')
  } finally {
    characterSaving.value = false
  }
}

async function submitUpload() {
  if (!uploadFiles.value.length) {
    ElMessage.warning('Please select images')
    return
  }
  uploading.value = true
  const data = new FormData()
  uploadFiles.value.forEach((file) => {
    if (file.raw) data.append('files', file.raw)
  })
  data.append('work_ids', character.value?.work_id ? String(character.value.work_id) : '')
  data.append('character_ids', String(characterId.value))
  data.append('rating', uploadForm.rating)
  data.append('is_public', String(uploadForm.is_public))
  if (uploadForm.source_url) data.append('source_url', uploadForm.source_url)
  if (uploadForm.artist_name) data.append('artist_name', uploadForm.artist_name)
  try {
    const result = await galleryApi.uploadImages(data)
    ElMessage.success(`Uploaded ${result.items.length} images`)
    uploadFiles.value = []
    await Promise.all([loadCharacter(), loadImages()])
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Upload failed')
  } finally {
    uploading.value = false
  }
}

watch(characterId, async () => {
  if (!Number.isFinite(characterId.value) || characterId.value <= 0) return
  character.value = null
  images.value = []
  imageTotal.value = 0
  imagePage.value = 1
  await Promise.all([loadCharacter(), loadImages()])
}, { immediate: true })

onBeforeUnmount(() => {
  characterRequestSeq += 1
  imageRequestSeq += 1
})
</script>

<template>
  <el-skeleton v-if="pageLoading && !character" :rows="8" animated />
  <div v-else-if="character" class="admin-detail-page">
    <div class="admin-detail-topbar">
      <el-button :icon="ArrowLeft" @click="router.push(backTarget)">{{ backButtonLabel }}</el-button>
    </div>

    <section class="profile-head">
      <ResponsiveImage
        v-if="character.avatar_image"
        :image="character.avatar_image"
        :alt="character.name"
        img-class="cover-image"
        variant="preview"
        prefer-hdr
        prefer-animated
      />
      <div v-else class="cover-image"></div>
      <div>
        <h1>{{ character.name }}</h1>
        <p class="muted">
          <RouterLink v-if="character.work" :to="`/admin/works/${character.work.id}`">{{ character.work.name }}</RouterLink>
          <span v-if="character.original_name"> · {{ character.original_name }}</span>
        </p>
        <p>{{ character.description || 'No description yet' }}</p>
        <div class="chip-row">
          <el-tag type="success">Auto-linked work: {{ character.work?.name || 'None' }}</el-tag>
          <el-tag type="warning">Auto-linked character: {{ character.name }}</el-tag>
          <el-button type="primary" :icon="Edit" @click="openEditCharacter">Edit details</el-button>
        </div>
      </div>
    </section>

    <section class="media-section admin-detail-upload-panel">
      <div class="section-title media-section-title">
        <div>
          <h2>Upload images</h2>
          <span class="muted">Uploads here are automatically linked to the current work and character — no need to fill them in again.</span>
        </div>
      </div>
      <div class="admin-detail-upload-grid">
        <el-upload
          v-model:file-list="uploadFiles"
          drag
          multiple
          :show-file-list="true"
          :auto-upload="false"
          :accept="imageUploadAccept"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">Drag images here or click to select</div>
        </el-upload>
        <el-form label-width="82px">
          <el-form-item label="Author">
            <el-input v-model="uploadForm.artist_name" />
          </el-form-item>
          <el-form-item label="Source">
            <el-input v-model="uploadForm.source_url" />
          </el-form-item>
          <el-form-item label="Rating">
            <el-radio-group v-model="uploadForm.rating">
              <el-radio-button label="safe">safe</el-radio-button>
              <el-radio-button label="sensitive">sensitive</el-radio-button>
              <el-radio-button label="hidden">hidden</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="Public">
            <el-switch v-model="uploadForm.is_public" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="uploading" :disabled="!uploadFiles.length" @click="submitUpload">Upload to current character</el-button>
          </el-form-item>
        </el-form>
      </div>
    </section>

    <section class="media-section">
      <div class="section-title media-section-title">
        <div>
          <h2>Current images</h2>
          <span class="muted">{{ imagePageSize }} per page, {{ imageTotal }} total</span>
        </div>
        <el-pagination
          v-if="imageTotal > imagePageSize"
          v-model:current-page="imagePage"
          small
          background
          layout="prev, pager, next"
          :page-size="imagePageSize"
          :total="imageTotal"
          @current-change="changeImagePage"
        />
      </div>
      <ImageMasonry :images="images" :loading="imageLoading" />
    </section>

    <el-dialog v-model="characterDialog" title="Edit character details" width="680px">
      <el-form label-width="92px">
        <el-form-item label="Name"><el-input v-model="characterForm.name" /></el-form-item>
        <el-form-item label="Original name"><el-input v-model="characterForm.original_name" /></el-form-item>
        <el-form-item label="Aliases"><el-input v-model="characterForm.aliases" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="Description"><el-input v-model="characterForm.description" type="textarea" :rows="5" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="characterDialog = false">Cancel</el-button>
        <el-button type="primary" :loading="characterSaving" @click="saveCharacter">Save</el-button>
      </template>
    </el-dialog>
  </div>
</template>
