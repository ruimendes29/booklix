import { ref } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'
import LibraryView from './views/LibraryView.vue'
import SearchView from './views/SearchView.vue'

// Histórico por hash (#/pesquisa?q=…): o servidor só serve o index.html e o voltar do browser funciona.
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView, meta: { title: 'Início' } },
    { path: '/pesquisa', name: 'search', component: SearchView, meta: { title: 'Pesquisa' } },
    { path: '/descarregados', name: 'library', component: LibraryView, meta: { title: 'A minha biblioteca' } },
  ],
  scrollBehavior(to, from, saved) {
    if (to.path === from.path) return false // abrir/fechar o livro ou mudar filtros não mexe no scroll
    return saved || { top: 0 }
  },
})

// Há página anterior dentro da app? O vue-router guarda-a em history.state.back (null na primeira entrada).
export const canGoBack = ref(false)
router.afterEach(() => {
  canGoBack.value = window.history.state?.back != null
})

export default router
