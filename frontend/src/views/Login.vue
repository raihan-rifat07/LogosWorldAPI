<script setup>
import '../styles/admin-features.css'
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { setAuthSession } from '../api/client'
import { galleryApi } from '../api/gallery'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const ssoEnabled = ref(false)
const ssoReady = ref(false)
const ssoNotice = ref('')
function beginSSO() { window.location.assign('/api/auth/sso/start') }
fetch('/api/auth/config', { credentials: 'same-origin', cache: 'no-store' }).then(async response => {
  if (!response.ok) throw new Error('Sign-in service is temporarily unavailable')
  const config = await response.json()
  ssoEnabled.value = config.mode === 'sso'
  ssoReady.value = true
  if (!ssoEnabled.value) return
  if (route.query.sso_error) ssoNotice.value = 'Single sign-on did not complete. Please confirm the account authorization and try again.'
  else if (route.query.loggedout) ssoNotice.value = 'Signed out of the single sign-on account.'
  else beginSSO()
}).catch(() => { ssoNotice.value = 'Sign-in service is temporarily unavailable, please try again later.' })
const form = reactive({
  username: '',
  password: ''
})

async function submit() {
  if (!form.username.trim() || !form.password) {
    ElMessage.warning('Please enter your username and password')
    return
  }
  loading.value = true
  try {
    const session = await galleryApi.login({
      username: form.username.trim(),
      password: form.password
    })
    setAuthSession(session)
    if (session.password_change_required) {
      ElMessage.warning('This account still uses the old default password. Please set a new password now')
      await router.replace({ path: '/admin/settings', query: { password_change: '1' } })
      return
    }
    await router.replace(route.query.redirect || '/admin')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || 'Sign-in failed')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="login-page">
    <section class="login-panel">
      <div class="login-panel__shine"></div>
      <div class="login-panel__poster">
        <img src="/logo.svg" alt="LogosWorld" />
      </div>
      <div v-if="ssoEnabled || !ssoReady" class="sso-login">
        <h2>LogosWorld single sign-on</h2>
        <p>{{ ssoNotice || 'Use your single sign-on account to manage your LogosWorld gallery.' }}</p>
        <el-button v-if="ssoEnabled" type="primary" size="large" style="width: 100%" @click="beginSSO">Sign in with SSO</el-button>
      </div>
      <el-form v-if="ssoReady && !ssoEnabled" label-position="top" @submit.prevent>
        <el-form-item label="Username">
          <el-input v-model="form.username" :prefix-icon="User" autocomplete="username" @keyup.enter="submit" />
        </el-form-item>
        <el-form-item label="Password">
          <el-input
            v-model="form.password"
            :prefix-icon="Lock"
            type="password"
            show-password
            autocomplete="current-password"
            @keyup.enter="submit"
          />
        </el-form-item>
        <div class="login-actions">
          <el-button type="primary" size="large" :loading="loading" @click="submit">Sign in</el-button>
          <el-button size="large" plain @click="router.push('/')">Back to site</el-button>
        </div>
      </el-form>
    </section>
  </main>
</template>
