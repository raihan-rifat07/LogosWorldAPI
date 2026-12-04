<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '../../api/admin'

const featured = ref([])
const featuredLoading = ref(false)
const featuredSaving = ref(false)
const newSlug = ref('')

const cacheLoading = ref('')
const cacheMessage = ref('')

const passwordForm = ref({ current: '', new: '', confirm: '' })
const passwordSaving = ref(false)
const passwordMessage = ref('')
const passwordError = ref('')

async function loadFeatured() {
  featuredLoading.value = true
  try {
    const data = await adminApi.featuredList()
    featured.value = Array.isArray(data.featured) ? [...data.featured] : []
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to load the featured list')
  } finally {
    featuredLoading.value = false
  }
}

function addSlug() {
  const slug = newSlug.value.trim()
  if (!slug) return
  if (featured.value.includes(slug)) {
    ElMessage.warning('This brand is already in the featured list')
    return
  }
  featured.value = [...featured.value, slug]
  newSlug.value = ''
}

function removeSlug(index) {
  featured.value = featured.value.filter((_, i) => i !== index)
}

function moveSlug(index, offset) {
  const nextIndex = index + offset
  if (nextIndex < 0 || nextIndex >= featured.value.length) return
  const list = [...featured.value]
  const [slug] = list.splice(index, 1)
  list.splice(nextIndex, 0, slug)
  featured.value = list
}

async function saveFeatured() {
  featuredSaving.value = true
  try {
    await adminApi.setFeatured(featured.value)
    ElMessage.success('Featured order saved')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to save the featured list')
  } finally {
    featuredSaving.value = false
  }
}

async function clearCache(scope) {
  cacheLoading.value = scope
  cacheMessage.value = ''
  try {
    const result = await adminApi.clearCache(scope)
    const cleared = result?.cleared
    cacheMessage.value = cleared !== undefined
      ? `Cleared: ${Array.isArray(cleared) ? cleared.join(', ') : cleared}`
      : 'Cache cleared'
    ElMessage.success(cacheMessage.value)
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Failed to clear cache')
  } finally {
    cacheLoading.value = ''
  }
}

async function changePassword() {
  passwordMessage.value = ''
  passwordError.value = ''
  if (!passwordForm.value.current || !passwordForm.value.new) {
    passwordError.value = 'Please enter the current and new passwords'
    return
  }
  if (passwordForm.value.new !== passwordForm.value.confirm) {
    passwordError.value = 'The new passwords do not match'
    return
  }
  passwordSaving.value = true
  try {
    await adminApi.changePassword(passwordForm.value.current, passwordForm.value.new)
    passwordMessage.value = 'Password changed'
    passwordForm.value = { current: '', new: '', confirm: '' }
    ElMessage.success(passwordMessage.value)
  } catch (error) {
    passwordError.value = error?.response?.data?.detail || 'Failed to change password'
  } finally {
    passwordSaving.value = false
  }
}

onMounted(loadFeatured)
</script>

<template>
  <div class="admin-card">
    <div v-loading="featuredLoading" class="admin-settings-preferences">
      <section class="admin-preference-section">
        <div class="admin-preference-header">
          <div class="admin-preference-copy">
            <strong>Featured order</strong>
            <span>Order the home featured list by brand slug; move items up or down, then save to apply.</span>
          </div>
          <el-button type="primary" :loading="featuredSaving" @click="saveFeatured">Save featured order</el-button>
        </div>
        <div class="admin-toolbar" style="margin-bottom: 12px">
          <el-input
            v-model="newSlug"
            clearable
            placeholder="Enter a brand slug, e.g. apple"
            style="width: 280px"
            @keyup.enter="addSlug"
          />
          <el-button type="primary" @click="addSlug">Add</el-button>
        </div>
        <div v-if="featured.length" class="api-key-list">
          <div v-for="(slug, index) in featured" :key="slug" class="api-key-row">
            <div class="api-key-row__heading">
              <strong class="api-key-row__name">{{ index + 1 }}. {{ slug }}</strong>
            </div>
            <div class="admin-batch-actions">
              <el-button size="small" :disabled="index === 0" @click="moveSlug(index, -1)">Move up</el-button>
              <el-button size="small" :disabled="index === featured.length - 1" @click="moveSlug(index, 1)">Move down</el-button>
              <el-button size="small" plain @click="removeSlug(index)">Remove</el-button>
            </div>
          </div>
        </div>
        <div v-else class="home-slideshow-empty">No featured brands yet — enter a slug to add one.</div>
      </section>

      <section class="admin-preference-section">
        <div class="admin-preference-header">
          <div class="admin-preference-copy">
            <strong>Cache</strong>
            <span>Clear the brand cache, file cache, or all caches.</span>
          </div>
        </div>
        <div class="admin-batch-actions">
          <el-button :loading="cacheLoading === 'brands'" @click="clearCache('brands')">Clear brand cache</el-button>
          <el-button :loading="cacheLoading === 'files'" @click="clearCache('files')">Clear file cache</el-button>
          <el-button type="danger" :loading="cacheLoading === 'all'" @click="clearCache('all')">Clear all caches</el-button>
        </div>
        <p v-if="cacheMessage" class="muted" style="margin-top: 8px">{{ cacheMessage }}</p>
      </section>

      <section class="admin-preference-section">
        <div class="admin-preference-header">
          <div class="admin-preference-copy">
            <strong>Change password</strong>
            <span>Change the current admin account password.</span>
          </div>
        </div>
        <el-alert v-if="passwordError" :title="passwordError" type="error" show-icon :closable="false" style="margin-bottom: 12px" />
        <el-alert v-if="passwordMessage" :title="passwordMessage" type="success" show-icon :closable="false" style="margin-bottom: 12px" />
        <div class="admin-account-form" style="max-width: 420px">
          <div class="admin-account-field">
            <span>Current password</span>
            <el-input v-model="passwordForm.current" type="password" show-password autocomplete="current-password" />
          </div>
          <div class="admin-account-field">
            <span>New password</span>
            <el-input v-model="passwordForm.new" type="password" show-password autocomplete="new-password" />
          </div>
          <div class="admin-account-field">
            <span>Confirm new password</span>
            <el-input v-model="passwordForm.confirm" type="password" show-password autocomplete="new-password" @keyup.enter="changePassword" />
          </div>
          <el-button type="primary" :loading="passwordSaving" @click="changePassword">Change password</el-button>
        </div>
      </section>
    </div>
  </div>
</template>
