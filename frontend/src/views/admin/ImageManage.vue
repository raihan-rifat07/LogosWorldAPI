<script setup>
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import { mediaUrl } from '../../api/client'
import { galleryApi } from '../../api/gallery'
import { adminApi } from '../../api/admin'
import { orientationLabel } from '../../constants/orientations'

const images = ref([])
const works = ref([])
const total = ref(0)
const loading = ref(false)
const hiddenSlugs = ref(new Set())
const busySlugs = ref(new Set())
const q = ref('')
const page = ref(1)
const pageSize = ref(48)
const pageSizeOptions = [20, 48, 100]
const optionLoading = reactive({ works: false })
let listRequestSeq = 0
const filters = reactive({
  work_id: undefined
})

function brandSlug(row) {
  return row.slug || row.works?.[0]?.id || ''
}

function brandName(row) {
  return row.works?.[0]?.name || row.original_filename || row.filename || brandSlug(row) || `#${row.id}`
}

function categoryName(row) {
  return (row.works || []).map((item) => item.name).filter(Boolean).join(', ') || '-'
}

function tagNames(row) {
  return (row.characters || []).map((item) => item.name).filter(Boolean).join(', ') || '-'
}

// PNG/SVG counts are only shown when the backend actually provides them;
// image-like objects in this API carry no count fields, so these stay hidden.
function fileCount(row, kind) {
  const direct = row[`${kind}_count`]
  if (direct !== undefined && direct !== null) return direct
  const list = row[`${kind}_files`]
  if (Array.isArray(list)) return list.length
  const counts = row.file_counts || row.counts
  if (counts && counts[kind] !== undefined && counts[kind] !== null) return counts[kind]
  return undefined
}

function isHidden(row) {
  return hiddenSlugs.value.has(brandSlug(row))
}

function isBusy(slug) {
  return busySlugs.value.has(slug)
}

async function loadHidden() {
  try {
    const data = await adminApi.hiddenList()
    hiddenSlugs.value = new Set(Array.isArray(data.hidden) ? data.hidden : [])
  } catch (error) {
    hiddenSlugs.value = new Set()
  }
}

async function loadWorks(query = '') {
  optionLoading.works = true
  try {
    const value = query.trim()
    const data = await galleryApi.works({ page_size: 100, ...(value ? { q: value } : {}) })
    works.value = data.items || []
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to load categories')
  } finally {
    optionLoading.works = false
  }
}

async function load() {
  const seq = ++listRequestSeq
  loading.value = true
  try {
    const data = await galleryApi.images({
      page: page.value,
      page_size: pageSize.value,
      ...(q.value.trim() ? { q: q.value.trim() } : {}),
      ...(filters.work_id ? { work_id: filters.work_id } : {})
    })
    if (seq !== listRequestSeq) return
    images.value = data.items || []
    total.value = data.total || 0
    await nextTick()
  } catch (error) {
    if (seq === listRequestSeq) ElMessage.error(error?.response?.data?.detail || 'Failed to load brands')
  } finally {
    if (seq === listRequestSeq) loading.value = false
  }
}

function reloadFromFirstPage() {
  page.value = 1
  load()
}

function resetFilters() {
  q.value = ''
  filters.work_id = undefined
  reloadFromFirstPage()
}

function changePage(current) {
  page.value = current
  load()
}

function changePageSize(size) {
  pageSize.value = size
  page.value = 1
  load()
}

async function toggleHidden(row) {
  const slug = brandSlug(row)
  if (!slug || isBusy(slug)) return
  const nextHidden = !isHidden(row)
  busySlugs.value = new Set([...busySlugs.value, slug])
  try {
    await adminApi.setHidden(slug, nextHidden)
    const next = new Set(hiddenSlugs.value)
    if (nextHidden) next.add(slug)
    else next.delete(slug)
    hiddenSlugs.value = next
    ElMessage.success(nextHidden ? `Hidden ${slug}` : `Unhidden ${slug}`)
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Hide action failed')
  } finally {
    const next = new Set(busySlugs.value)
    next.delete(slug)
    busySlugs.value = next
  }
}

async function refreshBrand(row) {
  const slug = brandSlug(row)
  if (!slug || isBusy(slug)) return
  busySlugs.value = new Set([...busySlugs.value, slug])
  try {
    await adminApi.refreshBrand(slug)
    ElMessage.success(`Refreshed ${slug}`)
    await load()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Refresh failed')
  } finally {
    const next = new Set(busySlugs.value)
    next.delete(slug)
    busySlugs.value = next
  }
}

onMounted(async () => {
  await Promise.all([loadHidden(), loadWorks()])
  await load()
})
</script>

<template>
  <div class="admin-card">
    <div class="admin-toolbar">
      <el-input v-model="q" clearable placeholder="Search brands" :prefix-icon="Search" style="width: 220px" @keyup.enter="reloadFromFirstPage" />
      <el-select
        v-model="filters.work_id"
        clearable
        filterable
        remote
        reserve-keyword
        placeholder="Search categories"
        style="width: 190px"
        :loading="optionLoading.works"
        :remote-method="loadWorks"
        @change="reloadFromFirstPage"
        @visible-change="(visible) => visible && loadWorks()"
      >
        <el-option v-for="work in works" :key="work.id" :label="work.name" :value="work.id" />
      </el-select>
      <el-button @click="reloadFromFirstPage">Search</el-button>
      <el-button @click="resetFilters">Reset</el-button>
    </div>

    <el-table
      v-loading="loading"
      :data="images"
      row-key="id"
    >
      <el-table-column label="Preview" width="92">
        <template #default="{ row }">
          <el-image
            class="admin-image-thumb"
            :src="mediaUrl(row, 'thumbnail')"
            fit="cover"
          />
        </template>
      </el-table-column>
      <el-table-column label="Brand" min-width="190">
        <template #default="{ row }">
          <strong>{{ brandName(row) }}</strong>
          <div class="muted">{{ brandSlug(row) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="Category" min-width="160">
        <template #default="{ row }">{{ categoryName(row) }}</template>
      </el-table-column>
      <el-table-column label="Tags" min-width="160">
        <template #default="{ row }">{{ tagNames(row) }}</template>
      </el-table-column>
      <el-table-column label="Size" width="130">
        <template #default="{ row }">
          {{ row.width }} x {{ row.height }} · {{ orientationLabel(row.orientation) }}
        </template>
      </el-table-column>
      <el-table-column label="PNG" width="80">
        <template #default="{ row }">
          <span v-if="fileCount(row, 'png') !== undefined">{{ fileCount(row, 'png') }}</span>
          <span v-else class="muted">-</span>
        </template>
      </el-table-column>
      <el-table-column label="SVG" width="80">
        <template #default="{ row }">
          <span v-if="fileCount(row, 'svg') !== undefined">{{ fileCount(row, 'svg') }}</span>
          <span v-else class="muted">-</span>
        </template>
      </el-table-column>
      <el-table-column label="Status" width="90">
        <template #default="{ row }">
          <el-tag :type="isHidden(row) ? 'info' : 'success'">{{ isHidden(row) ? 'Hidden' : 'Visible' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Actions" width="200" fixed="right">
        <template #default="{ row }">
          <el-button
            size="small"
            :loading="isBusy(brandSlug(row))"
            @click="toggleHidden(row)"
          >
            {{ isHidden(row) ? 'Unhide' : 'Hidden' }}
          </el-button>
          <el-button
            size="small"
            type="primary"
            :icon="Refresh"
            :loading="isBusy(brandSlug(row))"
            @click="refreshBrand(row)"
          >
            Refresh
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="admin-pagination">
      <el-pagination
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="pageSizeOptions"
        :total="total"
        background
        layout="total, sizes, prev, pager, next, jumper"
        @current-change="changePage"
        @size-change="changePageSize"
      />
    </div>
  </div>
</template>
