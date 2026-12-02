<script setup>
defineOptions({ name: 'SearchView' })
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, loadSettings, saveFilters, savedFilters, session } from '../api'
import { RULES, check, rule } from '../rules'
import BookCard from '../components/BookCard.vue'

const emit = defineEmits(['open'])
const route = useRoute()
const router = useRouter()

// A pesquisa e os filtros vivem no URL (#/pesquisa?q=…), por isso o "voltar" do browser repõe-nos.
// Filtro que não está no URL = o guardado no servidor (inglês e EPUB por omissão). Vazio no URL = sem filtro.
const SAVED = ['language', 'extension', 'yearFrom', 'yearTo']
const fromRoute = () => ({
  author: String(route.query.autor || ''), // ao carregar num autor: só livros dele (não fica guardado)
  ...Object.fromEntries(SAVED.map((k) => [k, k in route.query ? String(route.query[k] ?? '') : savedFilters[k]])),
})
const query = ref(String(route.query.q || ''))
const filters = reactive(fromRoute())

// Com keep-alive esta vista continua viva noutras páginas: só segue o URL enquanto é a página atual.
watch(() => route.fullPath, () => {
  if (route.name !== 'search') return
  query.value = String(route.query.q || '')
  Object.assign(filters, fromRoute())
})
watch(filters, () => {
  if (route.name !== 'search') return
  const q = { q: query.value }
  if (filters.author) q.autor = filters.author
  for (const k of SAVED) q[k] = filters[k] ?? "" // limpar um campo dá null, e o router deitava fora a chave (voltava o guardado)
  if (route.query.livro) q.livro = route.query.livro
  router.replace({ query: q })
  // Guarda os filtros no servidor (para valerem noutros browsers), sem ser a cada tecla.
  clearTimeout(saveTimer)
  if (filtersValid.value) saveTimer = setTimeout(() => saveFilters(Object.fromEntries(SAVED.map((k) => [k, filters[k]]))).catch(() => {}), 500)
}, { deep: true })
let saveTimer

const languages = ref([])
const books = ref([])
const page = ref(0)
const hasMore = ref(true)
const error = ref(null)
const firstLoad = ref(false)
let seq = 0
let controller = null

const extensions = [{ title: 'Todos', value: '' }, ...RULES.extension.values.map((v) => ({ title: v.toUpperCase(), value: v }))]
const filtersValid = computed(() => ['yearFrom', 'yearTo'].every((k) => check(k, filters[k]) === null))
// Muda sempre que a pesquisa muda: recomeça a lista e o scroll infinito.
const signature = computed(() => JSON.stringify([query.value, filters]))

onMounted(async () => {
  try {
    const map = await api('languages')
    languages.value = Object.entries(map).map(([value, title]) => ({ value, title })).sort((a, b) => a.title.localeCompare(b.title))
  } catch {
    /* sem lista de línguas o filtro fica vazio */
  }
})

async function fetchPage(n) {
  controller?.abort()
  controller = new AbortController()
  const mine = ++seq
  const res = await api('search', {
    params: { query: query.value, ...filters, page: n },
    signal: controller.signal,
  })
  if (mine !== seq) return null // resposta antiga: ignora
  return res
}

let generation = 0
let settingsApplied = false
async function reset() {
  // Pode arrancar uma pesquisa nova a meio de outra (ex.: a sessão chega depois): só a mais recente mexe no estado.
  const mine = ++generation
  window.scrollTo({ top: 0 })
  books.value = []
  page.value = 0
  hasMore.value = true
  error.value = null
  firstLoad.value = true // esqueletos já, mesmo enquanto se esperam os filtros guardados
  // Só na primeira pesquisa: os filtros guardados chegam do servidor depois de a página abrir. Os que o URL
  // não traz passam a ser os guardados. Depois disto nunca mais: ao limpar um campo o URL ainda é o antigo
  // (o router.replace não terminou) e o filtro voltava.
  if (!settingsApplied) {
    await loadSettings()
    settingsApplied = true
    if (mine !== generation) return
    const missing = SAVED.filter((k) => !(k in route.query) && filters[k] !== savedFilters[k])
    if (missing.length) {
      missing.forEach((k) => (filters[k] = savedFilters[k])) // muda a assinatura: esta função volta a correr
      return
    }
  }
  if (!filtersValid.value || check('query', query.value)) {
    firstLoad.value = false
    return
  }
  await loadMore()
  if (mine === generation) firstLoad.value = false
}

async function loadMore() {
  try {
    const res = await fetchPage(page.value + 1)
    if (!res) return 'ok'
    books.value.push(...res.books)
    page.value += 1
    hasMore.value = res.hasMore
    return res.hasMore ? 'ok' : 'empty'
  } catch (e) {
    if (e.name === 'AbortError') return 'ok'
    error.value = e.status === 401 ? null : e.message
    hasMore.value = false
    return 'error'
  }
}

async function onLoad({ done }) {
  if (!hasMore.value || firstLoad.value || page.value === 0) return done('empty')
  done(await loadMore())
}

watch(signature, reset, { immediate: true })
// Só depois de um login a sério (false → true); a primeira leitura da sessão (null → true) não repete a pesquisa.
watch(() => session.loggedIn, (now, before) => now && before === false && reset())
</script>

<template>
  <v-container fluid class="px-4">
    <h1 class="text-h5 font-weight-bold mb-4">{{ filters.author ? `Livros de ${filters.author}` : `Resultados para “${query}”` }}</h1>
    <v-chip v-if="filters.author" closable prepend-icon="mdi-account-edit-outline" class="mb-4" close-label="Tirar o filtro de autor" @click:close="filters.author = ''">
      Autor: {{ filters.author }}
    </v-chip>

    <!-- Todos com o mesmo variant, density e espaço de mensagem: a mesma altura, e um erro não faz saltar a linha. -->
    <div class="filters mb-2">
      <v-autocomplete
        v-model="filters.language"
        :items="languages"
        label="Língua"
        variant="outlined"
        density="comfortable"
        auto-select-first
        clearable
        @click:clear="filters.language = ''"
      />
      <v-select v-model="filters.extension" :items="extensions" label="Formato" variant="outlined" density="comfortable" />
      <v-text-field v-model="filters.yearFrom" label="Desde o ano" inputmode="numeric" variant="outlined" density="comfortable" :rules="[rule('yearFrom')]" />
      <v-text-field v-model="filters.yearTo" label="Até ao ano" inputmode="numeric" variant="outlined" density="comfortable" :rules="[rule('yearTo')]" />
    </div>

    <div v-if="session.loggedIn === false && !books.length" class="empty">
      <v-icon icon="mdi-account-lock-outline" size="48" class="mb-3" />
      <p class="mb-4">A pesquisa precisa de sessão na Z-Library.</p>
      <v-btn color="primary" min-width="160" @click="session.prompt = true">Entrar</v-btn>
    </div>

    <div v-else-if="error && !books.length" class="empty" role="alert">
      <v-icon icon="mdi-cloud-alert-outline" size="48" color="error" class="mb-3" />
      <p class="mb-4">{{ error }}</p>
      <v-btn color="primary" min-width="160" @click="reset">Tentar outra vez</v-btn>
    </div>

    <div v-else-if="firstLoad" class="grid" aria-busy="true" aria-label="A pesquisar">
      <v-skeleton-loader v-for="n in 12" :key="n" type="image" height="225" />
    </div>

    <div v-else-if="!filtersValid" class="empty">
      <v-icon icon="mdi-filter-remove-outline" size="48" class="mb-3" />
      <p>Corrige os filtros acima para pesquisar.</p>
    </div>

    <div v-else-if="!books.length" class="empty">
      <v-icon icon="mdi-book-search-outline" size="48" class="mb-3" />
      <p>Nenhum livro corresponde à pesquisa e aos filtros. Experimenta outro formato ou outra língua.</p>
    </div>

    <v-infinite-scroll v-else :key="signature" :items="books" @load="onLoad">
      <div class="grid">
        <BookCard v-for="b in books" :key="b.id" :book="b" style="--card-w: 100%" @open="emit('open', $event)" />
      </div>
      <template #empty><span class="text-medium-emphasis py-4">Não há mais resultados.</span></template>
      <template #error><span class="text-error py-4">{{ error }}</span></template>
    </v-infinite-scroll>
  </v-container>
</template>

<style scoped>
.filters {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 4px 16px;
  align-items: start;
  max-width: 900px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 24px 16px;
  width: 100%;
}
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 48px 16px;
}
</style>
