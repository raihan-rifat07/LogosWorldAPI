import { api } from './client'

export const adminApi = {
  stats() {
    return api.get('/admin/stats').then((r) => r.data)
  },
  hiddenList() {
    return api.get('/admin/hidden').then((r) => r.data)
  },
  setHidden(slug, hidden) {
    return api.post('/admin/hidden', { slug, hidden }).then((r) => r.data)
  },
  featuredList() {
    return api.get('/admin/featured').then((r) => r.data)
  },
  setFeatured(featured) {
    return api.post('/admin/featured', { featured }).then((r) => r.data)
  },
  clearCache(scope) {
    return api.post('/admin/cache/clear', { scope }).then((r) => r.data)
  },
  refreshBrand(slug) {
    return api.post(`/admin/brand/${encodeURIComponent(slug)}/refresh`).then((r) => r.data)
  },
  changePassword(current, next) {
    return api.post('/admin/password/change', { current, new: next }).then((r) => r.data)
  }
}
