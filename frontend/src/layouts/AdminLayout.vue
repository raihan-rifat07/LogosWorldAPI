<script setup>
import '../styles/admin-features.css'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  DataBoard,
  Close,
  Menu as MenuIcon,
  Picture,
  Setting,
  SwitchButton
} from '@element-plus/icons-vue'
import { AUTH_SESSION_CHANGED_EVENT, clearAuthSession, getAuthAvatar, getAuthDisplayName } from '../api/client'
import { galleryApi } from '../api/gallery'

const router = useRouter()
const route = useRoute()
const displayName = ref(getAuthDisplayName() || 'admin')
const avatarUrl = ref(getAuthAvatar() || '/logo.svg')
const mobileMenuOpen = ref(false)
const pageTitle = computed(() => route.meta?.title || 'Dashboard')

const activeMenu = computed(() => {
  if (route.path === '/admin') return '/admin'
  if (route.path.startsWith('/admin/images')) return '/admin/images'
  if (route.path.startsWith('/admin/settings')) return '/admin/settings'
  return '/admin'
})

function syncAdminProfile() {
  displayName.value = getAuthDisplayName() || 'admin'
  avatarUrl.value = getAuthAvatar() || '/logo.svg'
}

function openAccountSettings() {
  router.push({ path: '/admin/settings', query: { account: '1' } })
}

async function logout() {
  let redirectTo = ''
  try {
    const result = await galleryApi.logout()
    redirectTo = result.redirect_to || ''
  } finally {
    clearAuthSession()
    if (redirectTo) window.location.assign(redirectTo)
    else router.replace('/login?loggedout=1')
  }
}

watch(
  () => route.fullPath,
  () => {
    mobileMenuOpen.value = false
  }
)

onMounted(() => window.addEventListener(AUTH_SESSION_CHANGED_EVENT, syncAdminProfile))
onBeforeUnmount(() => window.removeEventListener(AUTH_SESSION_CHANGED_EVENT, syncAdminProfile))
</script>

<template>
  <el-container class="admin-shell" :class="{ 'is-menu-open': mobileMenuOpen }">
    <button
      class="admin-menu-backdrop"
      type="button"
      aria-label="Close admin menu"
      @click="mobileMenuOpen = false"
    ></button>
    <el-aside width="216px" class="admin-aside">
      <RouterLink class="admin-brand" to="/">
        <img class="brand-avatar" :src="avatarUrl" alt="LogosWorld" />
        <span class="brand-copy">
          <strong>LogosWorld</strong>
          <small>Admin control</small>
        </span>
      </RouterLink>
      <div class="admin-mobile-drawer-head">
        <span>Admin menu</span>
        <el-button :icon="Close" circle text aria-label="Close admin menu" @click="mobileMenuOpen = false" />
      </div>
      <el-menu router :default-active="activeMenu" class="admin-menu">
        <el-menu-item index="/admin">
          <el-icon><DataBoard /></el-icon>
          <span>Dashboard</span>
        </el-menu-item>
        <el-menu-item index="/admin/images">
          <el-icon><Picture /></el-icon>
          <span>Brands</span>
        </el-menu-item>
        <el-menu-item index="/admin/settings">
          <el-icon><Setting /></el-icon>
          <span>Settings</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="admin-header">
        <div class="admin-title">
          <el-button
            class="admin-mobile-menu-button"
            :icon="MenuIcon"
            circle
            aria-label="Open admin menu"
            @click="mobileMenuOpen = true"
          />
          <img class="admin-mobile-brand-avatar" :src="avatarUrl" alt="LogosWorld" />
          <span>{{ pageTitle }}</span>
        </div>
        <div class="admin-header-actions">
          <span class="admin-status-pill">Admin online</span>
          <button
            class="admin-profile-shortcut"
            type="button"
            title="Change account, nickname or password"
            aria-label="Change account, nickname or password"
            @click="openAccountSettings"
          >
            <img class="admin-user-avatar" :src="avatarUrl" alt="" />
            <span class="admin-profile-shortcut__name">{{ displayName }}</span>
          </button>
          <el-button @click="$router.push('/')">Back to site</el-button>
          <el-button :icon="SwitchButton" @click="logout">Log out</el-button>
        </div>
      </el-header>
      <el-main class="admin-main">
        <RouterView v-slot="{ Component, route }">
          <div :key="route.path" class="route-view">
            <component :is="Component" />
          </div>
        </RouterView>
      </el-main>
    </el-container>
  </el-container>
</template>
