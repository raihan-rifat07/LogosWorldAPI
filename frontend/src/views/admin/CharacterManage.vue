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

const characters = ref([])
const works = ref([])
const avatarImages = ref([])
const total = ref(0)
const router = useRouter()
const q = ref('')
const workId = ref()
const dialog = ref(false)
const loading = ref(false)
const saving = ref(false)
const workLoading = ref(false)
const avatarImageLoading = ref(false)
const uploadingAvatar = ref(false)
const page = ref(1)
const pageSize = 50
let listRequestSeq = 0
let workRequestSeq = 0
let avatarImageRequestSeq = 0
const form = reactive({
  id: null,
  work_id: null,
  name: '',
  original_name: '',
  aliases: '',
  description: '',
  avatar_image_id: null
})

const currentAvatar = computed(() => {
  const selected = avatarImages.value.find((image) => image.id === form.avatar_image_id)
  return mediaUrl(selected, 'thumbnail')
})

const avatarImageDisplayIds = computed(() => new Map(avatarImages.value.map((image, index) => [image.id, displayId(index)])))

function imageOptionLabel(image) {
  return `${image.original_filename || image.filename || 'Unnamed image'} · No. ${avatarImageDisplayIds.value.get(image.id) || '-'}`
}

async function loadWorks(query = '') {
  const seq = ++workRequestSeq
  workLoading.value = true
  try {
    const value = query.trim()
    const data = await galleryApi.works({ page_size: 100, ...(value ? { q: value } : {}) })
    if (seq !== workRequestSeq) return
    works.value = mergeSelectedOptions(works.value, [workId.value, form.work_id], data.items)
  } catch (error) {
    if (seq === workRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load work options')
  } finally {
    if (seq === workRequestSeq) workLoading.value = false
  }
}

async function loadAvatarImages(query = '') {
  const seq = ++avatarImageRequestSeq
  avatarImageLoading.value = true
  try {
    const value = query.trim()
    const data = await galleryApi.images({
      page_size: 100,
      public_only: false,
      ...(value ? { q: value } : {})
    })
    if (seq !== avatarImageRequestSeq) return
    avatarImages.value = mergeSelectedOptions(avatarImages.value, [form.avatar_image_id], data.items)
  } catch (error) {
    if (seq === avatarImageRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load avatar options')
  } finally {
    if (seq === avatarImageRequestSeq) avatarImageLoading.value = false
  }
}

async function loadOptions() {
  await Promise.all([loadWorks(), loadAvatarImages()])
}

async function load(resetPage = false) {
  const seq = ++listRequestSeq
  if (resetPage) page.value = 1
  loading.value = true
  try {
    const data = await galleryApi.characters({
      q: q.value,
      work_id: workId.value,
      page: page.value,
      page_size: pageSize
    })
    if (seq !== listRequestSeq) return
    characters.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq === listRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load characters')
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
    work_id: works.value[0]?.id || null,
    name: '',
    original_name: '',
    aliases: '',
    description: '',
    avatar_image_id: null
  })
  dialog.value = true
}

function edit(row) {
  Object.assign(form, {
    id: row.id,
    work_id: row.work_id,
    name: row.name,
    original_name: row.original_name || '',
    aliases: row.aliases || '',
    description: row.description || '',
    avatar_image_id: row.avatar_image_id
  })
  if (row.work && !works.value.some((work) => work.id === row.work.id)) {
    works.value.unshift(row.work)
  }
  if (row.avatar_image && !avatarImages.value.some((image) => image.id === row.avatar_image.id)) {
    avatarImages.value.unshift(row.avatar_image)
  }
  dialog.value = true
}

async function uploadAvatar(upload) {
  uploadingAvatar.value = true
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
      form.avatar_image_id = image.id
      if (!avatarImages.value.some((item) => item.id === image.id)) {
        avatarImages.value.unshift(image)
      }
      ElMessage.success('Avatar uploaded')
    }
    upload.onSuccess?.(result)
    return result
  } catch (error) {
    upload.onError?.(error)
    throw error
  } finally {
    uploadingAvatar.value = false
  }
}

async function save() {
  const { id, ...fields } = form
  const payload = { ...fields, avatar_image_id: form.avatar_image_id || null }
  saving.value = true
  try {
    if (id) await galleryApi.updateCharacter(id, payload)
    else await galleryApi.createCharacter(payload)
    dialog.value = false
    ElMessage.success('Saved')
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Save characterFailed')
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  const confirmed = await ElMessageBox.confirm(
    `Delete character ${row.name}?`,
    'Confirm delete',
    { type: 'warning' }
  ).then(() => true).catch(() => false)
  if (!confirmed) return
  try {
    await galleryApi.deleteCharacter(row.id)
    ElMessage.success('Deleted')
    if (characters.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'DeleteCharacterFailed')
  }
}

onMounted(async () => {
  await loadOptions()
  await load()
})
</script>

<template>
  <div class="admin-card">
    <div class="admin-toolbar">
      <el-input v-model="q" clearable placeholder="Search characters" :prefix-icon="Search" style="width: 220px" @clear="load(true)" @keyup.enter="load(true)" />
      <el-select
        v-model="workId"
        clearable
        filterable
        remote
        reserve-keyword
        placeholder="Search works"
        style="width: 220px"
        :loading="workLoading"
        :remote-method="loadWorks"
        @change="load(true)"
        @visible-change="(visible) => visible && loadWorks()"
      >
        <el-option v-for="work in works" :key="work.id" :label="work.name" :value="work.id" />
      </el-select>
      <el-button @click="load(true)">Search</el-button>
      <el-button type="primary" :icon="Plus" @click="create">Add character</el-button>
    </div>
    <el-table v-loading="loading" :data="characters" row-key="id">
      <el-table-column label="Avatar" width="92">
        <template #default="{ row }">
          <img
            v-if="row.avatar_image"
            :src="mediaUrl(row.avatar_image, 'thumbnail')"
            alt=""
            class="table-thumb"
          />
          <div v-else class="table-thumb"></div>
        </template>
      </el-table-column>
      <el-table-column label="No." width="80">
        <template #default="{ $index }">{{ displayId($index, page, pageSize) }}</template>
      </el-table-column>
      <el-table-column label="Name" min-width="160">
        <template #default="{ row }">
          <el-button link type="primary" class="admin-link-button" @click="router.push(`/admin/characters/${row.id}`)">
            {{ row.name }}
          </el-button>
        </template>
      </el-table-column>
      <el-table-column prop="original_name" label="Original name" min-width="160" />
      <el-table-column label="Work" min-width="160">
        <template #default="{ row }">
          <el-button
            v-if="row.work"
            link
            type="primary"
            class="admin-link-button"
            @click="router.push(`/admin/works/${row.work.id}`)"
          >
            {{ row.work.name }}
          </el-button>
          <span v-else>-</span>
        </template>
      </el-table-column>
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

    <el-dialog v-model="dialog" :title="form.id ? 'Edit character' : 'Add character'" width="680px">
      <el-form label-width="96px">
        <el-form-item label="Work">
          <el-select
            v-model="form.work_id"
            filterable
            remote
            reserve-keyword
            style="width: 100%"
            :loading="workLoading"
            :remote-method="loadWorks"
            @visible-change="(visible) => visible && loadWorks()"
          >
            <el-option v-for="work in works" :key="work.id" :label="work.name" :value="work.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Name"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="Original name"><el-input v-model="form.original_name" /></el-form-item>
        <el-form-item label="Aliases"><el-input v-model="form.aliases" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="Description"><el-input v-model="form.description" type="textarea" :rows="4" /></el-form-item>
        <el-form-item label="Avatar">
          <div class="avatar-editor">
            <img v-if="currentAvatar" :src="currentAvatar" alt="" class="avatar-preview" />
            <div v-else class="avatar-preview"></div>
            <div class="avatar-controls">
              <el-select
                v-model="form.avatar_image_id"
                clearable
                filterable
                remote
                reserve-keyword
                placeholder="Search uploaded images"
                style="width: 100%"
                :loading="avatarImageLoading"
                :remote-method="loadAvatarImages"
                @visible-change="(visible) => visible && loadAvatarImages()"
              >
                <el-option
                  v-for="image in avatarImages"
                  :key="image.id"
                  :label="imageOptionLabel(image)"
                  :value="image.id"
                />
              </el-select>
              <el-upload :accept="imageUploadAccept" :show-file-list="false" :http-request="uploadAvatar">
                <el-button :icon="UploadFilled" :loading="uploadingAvatar">Upload avatar</el-button>
              </el-upload>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">Cancel</el-button>
        <el-button type="primary" :loading="saving" @click="save">Save</el-button>
      </template>
    </el-dialog>
  </div>
</template>
