export const loadAdminLayout = () => import('../layouts/AdminLayout.vue')
export const loadGallery = () => import('../views/Gallery.vue')
export const loadImageDetail = () => import('../views/ImageDetail.vue')
export const loadSharePage = () => import('../views/SharePage.vue')
export const loadWorkList = () => import('../views/WorkList.vue')
export const loadWorkDetail = () => import('../views/WorkDetail.vue')
export const loadCharacterList = () => import('../views/CharacterList.vue')
export const loadCharacterDetail = () => import('../views/CharacterDetail.vue')
export const loadTagList = () => import('../views/TagList.vue')
export const loadSearch = () => import('../views/Search.vue')
export const loadLogin = () => import('../views/Login.vue')
export const loadInstall = () => import('../views/Install.vue')
export const loadDashboard = () => import('../views/admin/Dashboard.vue')
export const loadImageManage = () => import('../views/admin/ImageManage.vue')
export const loadSettings = () => import('../views/admin/Settings.vue')

const routeLoaders = {
  gallery: loadGallery,
  'image-detail': loadImageDetail,
  share: loadSharePage,
  works: loadWorkList,
  'work-detail': loadWorkDetail,
  characters: loadCharacterList,
  'character-detail': loadCharacterDetail,
  tags: loadTagList,
  search: loadSearch,
  login: loadLogin,
  install: loadInstall,
  'admin-dashboard': loadDashboard,
  'admin-images': loadImageManage,
  'admin-settings': loadSettings
}

export function preloadRoute(routeName) {
  const loader = routeLoaders[routeName]
  return loader ? loader().catch(() => undefined) : Promise.resolve()
}
