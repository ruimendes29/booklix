<script setup>
defineOptions({ name: 'LibraryView' })
import { computed, onActivated, onDeactivated, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, homeVersion } from '../api'
import BookList from '../components/BookList.vue'

const emit = defineEmits(['send', 'open'])
const route = useRoute()
const router = useRouter()
// Separador no URL (?tab=gostos|kobo), com replace: o voltar do browser sai da página, não percorre separadores.
const tab = computed({
  get: () => (['gostos', 'kobo'].includes(route.query.tab) ? route.query.tab : 'descarregados'),
  set: (v) => router.replace({ query: v === 'descarregados' ? {} : { tab: v } }),
})
const selected = ref([])
watch(tab, () => (selected.value = []))

const books = ref(null)
const likes = ref(null)
const kobo = ref(null)
const usb = ref({ connected: false })
const error = ref(null)
const busy = ref(false)
const syncing = ref(false)
const syncError = ref(null)
const toDelete = ref(null) // lista de livros a apagar, à espera de confirmação
const deleteError = ref(null)
const notice = ref(null)

// Recarrega sempre que a página volta a aparecer (pode ter havido downloads, gostos ou syncs novos).
onActivated(load)
async function load() {
  error.value = null
  try {
    ;[books.value, likes.value, kobo.value, usb.value] = await Promise.all([
      api('library'), api('likes'), api('kobo/books'), api('kobo/usb'),
    ])
  } catch (e) {
    error.value = e.message
  }
}

const size = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.round(b / 1024)} KB`)
const date = (iso) => new Date(iso).toLocaleDateString('pt-PT', { day: 'numeric', month: 'short', year: 'numeric' })
const dateTime = (iso) => new Date(iso).toLocaleString('pt-PT', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const STATUS = { finished: ['Lido', 'success'], reading: ['A ler', 'primary'], unread: ['Por ler', undefined] }
const likedIds = computed(() => new Set((likes.value ?? []).map((b) => b.id)))

// O mesmo formato para os três separadores; `src` guarda o livro original para as ações.
const items = computed(() => {
  if (tab.value === 'gostos') {
    return (likes.value ?? []).map((b) => ({
      key: `like-${b.id}`, src: b, title: b.title, cover: b.cover, author: b.author,
      meta: [b.language?.name, b.extension?.toUpperCase()].filter(Boolean).join(' · '),
    }))
  }
  if (tab.value === 'kobo') {
    return (kobo.value?.books ?? []).map((b, i) => {
      const [text, color] = STATUS[b.status] ?? STATUS.unread
      return {
        key: `kobo-${i}`, src: b, title: b.title, cover: b.cover, author: b.author,
        meta: [b.author ? null : 'Autor desconhecido', b.id ? null : 'não encontrado na Z-Library'].filter(Boolean).join(' · '),
        chip: { text: b.status === 'reading' ? `${text} · ${b.percent}%` : text, color },
      }
    })
  }
  return (books.value ?? []).map((b) => ({
    key: `file-${b.file}`, src: b, title: b.title, cover: b.cover, author: b.author,
    meta: [b.language?.name, b.extension.toUpperCase(), size(b.size), date(b.downloadedAt)].filter(Boolean).join(' · '),
  }))
})
const loaded = computed(() => (tab.value === 'gostos' ? likes.value : tab.value === 'kobo' ? kobo.value : books.value) !== null)

async function setLike(list, liked) {
  busy.value = true
  try {
    for (const b of list.filter((x) => x.id)) {
      await api('likes', { body: { id: b.id, hash: b.hash, liked } })
    }
    likes.value = await api('likes')
    selected.value = []
    homeVersion.value++ // os gostos alimentam as recomendações
  } finally {
    busy.value = false
  }
}

const send = (list) => emit('send', { items: list.map((b) => ({ title: b.title, file: b.file })) })

async function confirmDelete() {
  busy.value = true
  deleteError.value = null
  try {
    let kept = 0 // livros que outro perfil ainda tem: saem só desta biblioteca, o ficheiro fica
    for (const b of toDelete.value) {
      kept += (await api('library/delete', { body: { file: b.file } })).trashed ? 0 : 1
      books.value = books.value.filter((x) => x.file !== b.file)
    }
    const n = toDelete.value.length
    notice.value = (n === 1 ? `«${toDelete.value[0].title}» foi apagado.` : `${n} livros foram apagados.`)
      + (kept ? ` ${kept === n ? '' : `${kept} de ${n}: `}ficam guardados para outro perfil que também os tem.` : '')
    toDelete.value = null
    selected.value = []
    homeVersion.value++
  } catch (e) {
    deleteError.value = e.message
  } finally {
    busy.value = false
  }
}

async function sync() {
  syncing.value = true
  syncError.value = null
  try {
    kobo.value = await api('kobo/sync', { body: {} })
    homeVersion.value++
  } catch (e) {
    syncError.value = e.message
  } finally {
    syncing.value = false
  }
}

// No separador do Kobo, ver de 3 em 3 s se o cabo foi ligado (o botão Sincronizar ativa-se sozinho).
let usbTimer
const pollUsb = (on) => {
  clearInterval(usbTimer)
  if (on) usbTimer = setInterval(async () => (usb.value = await api('kobo/usb').catch(() => usb.value)), 3000)
}
watch(() => tab.value === 'kobo' && route.name === 'library', pollUsb, { immediate: true })
onDeactivated(() => pollUsb(false))
</script>

<template>
  <v-container class="px-4" style="max-width: 960px">
    <h1 class="text-h5 font-weight-bold mb-4">A minha biblioteca</h1>
    <v-tabs v-model="tab" color="primary" class="mb-4">
      <v-tab value="descarregados" prepend-icon="mdi-download">Descarregados</v-tab>
      <v-tab value="gostos" prepend-icon="mdi-heart">Gostos</v-tab>
      <v-tab value="kobo" prepend-icon="mdi-book-open-page-variant">No Kobo</v-tab>
    </v-tabs>

    <p v-if="tab === 'descarregados'" class="text-medium-emphasis mb-2">Na pasta <strong>~/Books/Booklix</strong>, do mais recente para o mais antigo.</p>
    <p v-else-if="tab === 'gostos'" class="text-medium-emphasis mb-2">Os livros com coração. São o sinal mais forte para as recomendações.</p>
    <div v-else class="sync mb-2">
      <div class="text-medium-emphasis">
        <template v-if="kobo?.syncedAt">Último sync: {{ dateTime(kobo.syncedAt) }} · {{ kobo.books.length }} livros</template>
        <template v-else>Ainda não sincronizaste o Kobo.</template>
        <div class="text-caption">{{ usb.connected ? `Kobo ligado por cabo (${usb.name}).` : 'Liga o Kobo por cabo para sincronizar.' }} Só se lê a biblioteca; nada é alterado no Kobo.</div>
      </div>
      <v-btn color="primary" variant="flat" prepend-icon="mdi-sync" min-width="160" height="40" :disabled="!usb.connected" :loading="syncing" @click="sync">Sincronizar</v-btn>
    </div>
    <v-alert v-if="syncError && tab === 'kobo'" type="error" variant="tonal" density="compact" class="mb-2" role="alert">{{ syncError }}</v-alert>

    <div v-if="error" class="text-center py-12" role="alert">
      <p class="mb-4">{{ error }}</p>
      <v-btn color="primary" min-width="160" @click="load">Tentar outra vez</v-btn>
    </div>
    <v-skeleton-loader v-else-if="!loaded" type="list-item-avatar-two-line@4" />
    <div v-else-if="!items.length" class="text-center py-12">
      <v-icon :icon="tab === 'gostos' ? 'mdi-heart-outline' : 'mdi-bookshelf'" size="48" class="mb-3" />
      <p>{{ tab === 'gostos' ? 'Ainda não marcaste nenhum livro. Abre um livro e carrega no coração.' : tab === 'kobo' ? 'Sincroniza o Kobo para veres aqui os livros dele.' : 'Ainda não descarregaste nenhum livro.' }}</p>
    </div>

    <BookList v-else v-model:selected="selected" :items="items">
      <!-- Ações para os selecionados -->
      <template #bulk="{ items: sel }">
        <template v-if="tab === 'descarregados'">
          <v-btn variant="tonal" prepend-icon="mdi-send" :disabled="!sel.length" @click="send(sel.map((x) => x.src))">Enviar para o Kobo</v-btn>
          <v-btn variant="tonal" prepend-icon="mdi-delete-outline" :disabled="!sel.length" @click="(deleteError = null), (toDelete = sel.map((x) => x.src))">Apagar</v-btn>
        </template>
        <v-btn v-else-if="tab === 'gostos'" variant="tonal" prepend-icon="mdi-heart-off-outline" :disabled="!sel.length" :loading="busy" @click="setLike(sel.map((x) => x.src), false)">Tirar dos gostos</v-btn>
        <v-btn v-else variant="tonal" prepend-icon="mdi-heart" :disabled="!sel.some((x) => x.src.id)" :loading="busy" @click="setLike(sel.map((x) => x.src), true)">Gosto</v-btn>
      </template>

      <!-- Ações de cada livro -->
      <template #actions="{ item }">
        <template v-if="tab === 'descarregados'">
          <v-btn variant="tonal" prepend-icon="mdi-send" min-width="160" @click="send([item.src])">Enviar para o Kobo</v-btn>
          <v-btn variant="tonal" icon="mdi-delete-outline" :aria-label="`Apagar ${item.title}`" title="Apagar" @click="(deleteError = null), (toDelete = [item.src])" />
        </template>
        <template v-else>
          <v-btn variant="tonal" prepend-icon="mdi-book-open-variant" min-width="120" :disabled="!item.src.id" @click="emit('open', item.src)">Ver livro</v-btn>
          <v-btn
            variant="tonal"
            :color="likedIds.has(item.src.id) ? 'primary' : undefined"
            :icon="likedIds.has(item.src.id) ? 'mdi-heart' : 'mdi-heart-outline'"
            :disabled="!item.src.id || busy"
            :aria-pressed="likedIds.has(item.src.id)"
            :aria-label="likedIds.has(item.src.id) ? `Tirar ${item.title} dos gostos` : `Gosto de ${item.title}`"
            :title="item.src.id ? (likedIds.has(item.src.id) ? 'Tirar dos gostos' : 'Gosto') : 'Não encontrado na Z-Library'"
            @click="setLike([item.src], !likedIds.has(item.src.id))"
          />
        </template>
      </template>
    </BookList>

    <v-dialog :model-value="!!toDelete" max-width="460" persistent>
      <v-card class="pa-2">
        <v-card-title class="text-h6 text-wrap">{{ toDelete?.length > 1 ? `Apagar ${toDelete.length} livros?` : 'Apagar este livro?' }}</v-card-title>
        <v-card-text>
          <ul class="delete-list">
            <li v-for="b in toDelete" :key="b.file"><strong>{{ b.title }}</strong></li>
          </ul>
          <p class="text-medium-emphasis mt-2">Saem da tua biblioteca. Se nenhum outro perfil os tiver, os ficheiros vão para o Lixo do macOS; podes recuperá-los de lá enquanto não o esvaziares.</p>
          <v-alert v-if="deleteError" type="error" variant="tonal" density="compact" class="mt-3" role="alert">{{ deleteError }}</v-alert>
        </v-card-text>
        <v-card-actions class="justify-end ga-2 px-4 pb-4">
          <v-btn variant="text" min-width="120" :disabled="busy" @click="toDelete = null">Cancelar</v-btn>
          <v-btn color="error" variant="flat" min-width="120" prepend-icon="mdi-delete-outline" :loading="busy" @click="confirmDelete">Apagar</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar :model-value="!!notice" timeout="3000" @update:model-value="notice = null">{{ notice }}</v-snackbar>
  </v-container>
</template>

<style scoped>
.sync {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.delete-list {
  padding-left: 18px;
  max-height: 200px;
  overflow: auto;
}
</style>
