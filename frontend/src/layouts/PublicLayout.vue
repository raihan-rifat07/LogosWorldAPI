<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, Setting } from '@element-plus/icons-vue'
import { applyLightTheme } from '../stores/theme'
import { preloadRoute } from '../router/preload'

const route = useRoute()
const router = useRouter()

const isHomeLayoutActive = computed(() => route.name === 'home')

onMounted(applyLightTheme)

const searchText = ref('')

function submitSearch(value) {
  const q = value?.trim()
  if (q) router.push({ path: '/search', query: { q } })
}

function preload(routeName) {
  void preloadRoute(routeName)
}
</script>

<template>
  <div class="app-shell public-shell" :class="{ 'public-shell--home': isHomeLayoutActive }">
    <header class="top-nav">
      <RouterLink class="brand" to="/">
        <img class="brand-avatar" src="/logo.svg" alt="LogosWorld" />
        <span class="brand-copy">
          <strong>LogosWorld</strong>
          <small>Image archive</small>
        </span>
      </RouterLink>
      <nav class="nav-links">
        <RouterLink to="/">Home</RouterLink>
        <RouterLink to="/gallery" @pointerenter="preload('gallery')" @focus="preload('gallery')">Gallery</RouterLink>
        <RouterLink to="/works" @pointerenter="preload('works')" @focus="preload('works')">Works</RouterLink>
        <RouterLink to="/characters" @pointerenter="preload('characters')" @focus="preload('characters')">Characters</RouterLink>
        <RouterLink to="/tags" @pointerenter="preload('tags')" @focus="preload('tags')">Tags</RouterLink>
      </nav>
      <div class="nav-actions">
        <el-input
          v-model="searchText"
          class="nav-search"
          placeholder="Search works, characters"
          clearable
          :prefix-icon="Search"
          @focus="preload('search')"
          @keyup.enter="submitSearch(searchText)"
        />
        <el-button class="nav-entry-button" :icon="Setting" @pointerenter="preload('admin-dashboard')" @click="$router.push('/admin')">Admin</el-button>
      </div>
    </header>
    <main class="page-wrap" :class="{ 'page-wrap--home': isHomeLayoutActive }">
      <RouterView v-slot="{ Component, route: viewRoute }">
        <div :key="viewRoute.path" class="route-view" :class="{ 'route-view--home': viewRoute.name === 'home' }">
          <component :is="Component" />
        </div>
      </RouterView>
    </main>
  </div>
</template>
