<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Edit, Plus, Search, UploadFilled } from '@element-plus/icons-vue'
import { mediaUrl } from '../../api/client'
import { galleryApi } from '../../api/gallery'
import { imageUploadAccept } from '../../constants/uploadFormats'
import { displayId } from '../../utils/displayId'
import { mergeSelectedOptions } from '../../utils/remoteOptions'

const works = ref([])
const mediaImages = ref([])
const total = ref(0)
const router = useRouter()
const q = ref('')
const dialog = ref(false)
const loading = ref(false)
const saving = ref(false)
const mediaImageLoading = ref(false)
const uploadingCover = ref(false)
const uploadingBackdrop = ref(false)
const page = ref(1)
const pageSize = 50
let listRequestSeq = 0
let mediaImageRequestSeq = 0
const form = reactive({
  id: null,
  name: '',
  original_name: '',
  aliases: '',
  description: '',
  cover_image_id: null,
  backdrop_image_id: null,
  tagline: '',
  production_year: null,
  run_time_minutes: null,
  community_rating: null,
  content_rating: '',
  genres: '',
  studios: '',
  official_site: '',
  status: '',
  sort_order: 0
})

const currentCover = computed(() => {
  const selected = mediaImages.value.find((image) => image.id === form.cover_image_id)
  return mediaUrl(selected, 'thumbnail')
})

const currentBackdrop = computed(() => {
  const selected = mediaImages.value.find((image) => image.id === form.backdrop_image_id)
  return mediaUrl(selected, 'thumbnail')
})

const mediaImageDisplayIds = computed(() => new Map(mediaImages.value.map((image, index) => [image.id, displayId(index)])))

function imageOptionLabel(image) {
  return `${image.original_filename || image.filename || 'Unnamed image'} · No. ${mediaImageDisplayIds.value.get(image.id) || '-'}`
}

async function loadMediaImages(query = '') {
  const seq = ++mediaImageRequestSeq
  mediaImageLoading.value = true
  try {
    const value = query.trim()
    const data = await galleryApi.images({
      page_size: 100,
      public_only: false,
      ...(value ? { q: value } : {})
    })
    if (seq !== mediaImageRequestSeq) return
    mediaImages.value = mergeSelectedOptions(
      mediaImages.value,
      [form.cover_image_id, form.backdrop_image_id],
      data.items
    )
  } catch (error) {
    if (seq === mediaImageRequestSeq) {
      ElMessage.error(error?.response?.data?.detail || 'Failed to load image options')
    }
  } finally {
    if (seq === mediaImageRequestSeq) mediaImageLoading.value = false
  }
}

async function load(resetPage = false) {
  const seq = ++listRequestSeq
  if (resetPage) page.value = 1
  loading.value = true
  try {
    const data = await galleryApi.works({ q: q.value, page: page.value, page_size: pageSize })
    if (seq !== listRequestSeq) return
    works.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq === listRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load works')
  } finally {
    if (seq === listRequestSeq) loading.value = false
  }
}

function changePage(value) {
  page.value = value
  void load()
}

function create() {
  Object.assign(form, {
    id: null,
    name: '',
    original_name: '',
    aliases: '',
    description: '',
    cover_image_id: null,
    backdrop_image_id: null,
    tagline: '',
    production_year: null,
    run_time_minutes: null,
    community_rating: null,
    content_rating: '',
    genres: '',
    studios: '',
    official_site: '',
    status: '',
    sort_order: 0
  })
  dialog.value = true
}

function edit(row) {
  Object.assign(form, {
    id: row.id,
    name: row.name,
    original_name: row.original_name || '',
    aliases: row.aliases || '',
    description: row.description || '',
    cover_image_id: row.cover_image_id,
    backdrop_image_id: row.backdrop_image_id,
    tagline: row.tagline || '',
    production_year: row.production_year,
    run_time_minutes: row.run_time_minutes,
    community_rating: row.community_rating,
    content_rating: row.content_rating || '',
    genres: row.genres || '',
    studios: row.studios || '',
    official_site: row.official_site || '',
    status: row.status || '',
    sort_order: row.sort_order
  })
  if (row.cover_image && !mediaImages.value.some((image) => image.id === row.cover_image.id)) {
    mediaImages.value.unshift(row.cover_image)
  }
  if (row.backdrop_image && !mediaImages.value.some((image) => image.id === row.backdrop_image.id)) {
    mediaImages.value.unshift(row.backdrop_image)
  }
  dialog.value = true
}

async function uploadWorkImage(upload, target) {
  const loadingRef = target === 'cover' ? uploadingCover : uploadingBackdrop
  loadingRef.value = true
  const data = new FormData()
  data.append('files', upload.file)
  data.append('rating', 'safe')
  data.append('is_public', 'true')
  data.append('work_ids', '')
  data.append('character_ids', '')
  try {
    const result = await galleryApi.uploadImages(data)
    const image = result.items[0]?.image
    if (image) {
      if (target === 'cover') form.cover_image_id = image.id
      else form.backdrop_image_id = image.id
      if (!mediaImages.value.some((item) => item.id === image.id)) {
        mediaImages.value.unshift(image)
      }
      ElMessage.success(target === 'cover' ? 'Cover uploaded' : 'Backdrop uploaded')
    }
    upload.onSuccess?.(result)
    return result
  } catch (error) {
    upload.onError?.(error)
    throw error
  } finally {
    loadingRef.value = false
  }
}

function uploadCover(upload) {
  return uploadWorkImage(upload, 'cover')
}

function uploadBackdrop(upload) {
  return uploadWorkImage(upload, 'backdrop')
}

async function save() {
  const { id, ...fields } = form
  const payload = {
    ...fields,
    cover_image_id: form.cover_image_id || null,
    backdrop_image_id: form.backdrop_image_id || null,
    production_year: form.production_year || null,
    run_time_minutes: form.run_time_minutes || null,
    community_rating: form.community_rating || null
  }
  saving.value = true
  try {
    if (id) await galleryApi.updateWork(id, payload)
    else await galleryApi.createWork(payload)
    dialog.value = false
    ElMessage.success('Saved')
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'SaveWorkFailed')
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  const confirmed = await ElMessageBox.confirm(
    `Delete work ${row.name}?`,
    'Confirm delete',
    { type: 'warning' }
  ).then(() => true).catch(() => false)
  if (!confirmed) return
  try {
    await galleryApi.deleteWork(row.id)
    ElMessage.success('Deleted')
    if (works.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'DeleteWorkFailed')
  }
}

onMounted(async () => {
  await Promise.all([loadMediaImages(), load()])
})
</script>

<template>
  <div class="admin-card">
    <div class="admin-toolbar">
      <el-input v-model="q" clearable placeholder="Search works" :prefix-icon="Search" style="width: 260px" @clear="load(true)" @keyup.enter="load(true)" />
      <el-button @click="load(true)">Search</el-button>
      <el-button type="primary" :icon="Plus" @click="create">Add work</el-button>
      <span class="muted">{{ total }} total</span>
    </div>
    <el-table v-loading="loading" :data="works" row-key="id">
      <el-table-column label="Cover" width="92">
        <template #default="{ row }">
          <img
            v-if="row.cover_image"
            :src="mediaUrl(row.cover_image, 'thumbnail')"
            alt=""
            class="table-thumb"
          />
          <div v-else class="table-thumb"></div>
        </template>
      </el-table-column>
      <el-table-column label="No." width="80">
        <template #default="{ $index }">{{ displayId($index, page, pageSize) }}</template>
      </el-table-column>
      <el-table-column label="Name" min-width="180">
        <template #default="{ row }">
          <el-button link type="primary" class="admin-link-button" @click="router.push(`/admin/works/${row.id}`)">
            {{ row.name }}
          </el-button>
        </template>
      </el-table-column>
      <el-table-column prop="original_name" label="Original name" min-width="180" />
      <el-table-column prop="production_year" label="Year" width="100" />
      <el-table-column prop="community_rating" label="Rating" width="100" />
      <el-table-column prop="sort_order" label="Sort order" width="100" />
      <el-table-column label="Actions" width="150" fixed="right">
        <template #default="{ row }">
          <el-button circle :icon="Edit" @click="edit(row)" />
          <el-button circle type="danger" :icon="Delete" @click="remove(row)" />
        </template>
      </el-table-column>
    </el-table>
    <div v-if="total > pageSize" class="pagination-bar">
      <el-pagination
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next, total"
        @current-change="changePage"
      />
    </div>

    <el-dialog v-model="dialog" :title="form.id ? 'Edit work' : 'Add work'" width="820px">
      <el-form label-width="96px">
        <el-form-item label="Name"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="Original name"><el-input v-model="form.original_name" /></el-form-item>
        <el-form-item label="Tagline"><el-input v-model="form.tagline" /></el-form-item>
        <el-form-item label="Aliases"><el-input v-model="form.aliases" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="Description"><el-input v-model="form.description" type="textarea" :rows="5" /></el-form-item>
        <el-form-item label="Cover">
          <div class="avatar-editor">
            <img v-if="currentCover" :src="currentCover" alt="" class="avatar-preview" />
            <div v-else class="avatar-preview"></div>
            <div class="avatar-controls">
              <el-select
                v-model="form.cover_image_id"
                clearable
                filterable
                remote
                reserve-keyword
                placeholder="Search uploaded images"
                style="width: 100%"
                :loading="mediaImageLoading"
                :remote-method="loadMediaImages"
                @visible-change="(visible) => visible && loadMediaImages()"
              >
                <el-option
                  v-for="image in mediaImages"
                  :key="image.id"
                  :label="imageOptionLabel(image)"
                  :value="image.id"
                />
              </el-select>
              <el-upload :accept="imageUploadAccept" :show-file-list="false" :http-request="uploadCover">
                <el-button :icon="UploadFilled" :loading="uploadingCover">Upload cover</el-button>
              </el-upload>
            </div>
          </div>
        </el-form-item>
        <el-form-item label="Backdrop">
          <div class="avatar-editor">
            <img v-if="currentBackdrop" :src="currentBackdrop" alt="" class="avatar-preview" />
            <div v-else class="avatar-preview"></div>
            <div class="avatar-controls">
              <el-select
                v-model="form.backdrop_image_id"
                clearable
                filterable
                remote
                reserve-keyword
                placeholder="Search uploaded images"
                style="width: 100%"
                :loading="mediaImageLoading"
                :remote-method="loadMediaImages"
                @visible-change="(visible) => visible && loadMediaImages()"
              >
                <el-option
                  v-for="image in mediaImages"
                  :key="image.id"
                  :label="imageOptionLabel(image)"
                  :value="image.id"
                />
              </el-select>
              <el-upload :accept="imageUploadAccept" :show-file-list="false" :http-request="uploadBackdrop">
                <el-button :icon="UploadFilled" :loading="uploadingBackdrop">Upload backdrop</el-button>
              </el-upload>
            </div>
          </div>
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="Year"><el-input-number v-model="form.production_year" :min="1900" :max="2100" /></el-form-item>
          <el-form-item label="Runtime"><el-input-number v-model="form.run_time_minutes" :min="0" /></el-form-item>
          <el-form-item label="Rating"><el-input-number v-model="form.community_rating" :min="0" :max="10" :step="0.1" /></el-form-item>
          <el-form-item label="Rating"><el-input v-model="form.content_rating" /></el-form-item>
        </div>
        <el-form-item label="Genres"><el-input v-model="form.genres" placeholder="Separate multiple genres with commas" /></el-form-item>
        <el-form-item label="Studios"><el-input v-model="form.studios" /></el-form-item>
        <el-form-item label="Official site"><el-input v-model="form.official_site" /></el-form-item>
        <el-form-item label="Status"><el-input v-model="form.status" /></el-form-item>
        <el-form-item label="Sort order"><el-input-number v-model="form.sort_order" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">Cancel</el-button>
        <el-button type="primary" :loading="saving" @click="save">Save</el-button>
      </template>
    </el-dialog>
  </div>
</template>
