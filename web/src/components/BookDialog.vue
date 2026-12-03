<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import AuthorLinks from './AuthorLinks.vue'
import { api, homeVersion, refreshSession, session } from '../api'

// O livro escolhido (cartão) ou null; fechar põe null.
const book = defineModel({ type: Object, default: null })
const emit = defineEmits(['downloaded'])
const { smAndDown } = useDisplay()

const detail = ref(null)
const liked = ref(false)
const liking = ref(false)
const loadError = ref(null)
const job = ref(null)
const starting = ref(false)
let timer

// Num link direto (#/?livro=…) só há id e hash: o resto vem do detalhe.
const info = computed(() => (detail.value ? { ...book.value, ...detail.value } : book.value))
const open = computed({ get: () => !!book.value, set: (v) => !v && (book.value = null) })
const busy = computed(() => starting.value || ['preparing', 'downloading'].includes(job.value?.status))
const percent = computed(() => (job.value?.total ? Math.round((job.value.done / job.value.total) * 100) : null))

watch(book, async (b) => {
  clearInterval(timer)
  detail.value = null
  loadError.value = null
  job.value = null
  if (!b) return
  try {
    const [d, like] = await Promise.all([api(`book/${b.id}/${b.hash}`), api(`likes/${b.id}`).catch(() => ({ liked: false }))])
    detail.value = d
    liked.value = like.liked
  } catch (e) {
    loadError.value = e.message
  }
})
onUnmounted(() => clearInterval(timer))

// Gostos alimentam as recomendações do Gemini.
async function toggleLike() {
  liking.value = true
  try {
    liked.value = (await api('likes', { body: { id: detail.value.id, hash: detail.value.hash, liked: !liked.value } })).liked
    homeVersion.value++
  } finally {
    liking.value = false
  }
}

async function download(target = detail.value) {
  starting.value = true
  job.value = null
  try {
    const { jobId } = await api('download', { body: { id: target.id, hash: target.hash } })
    poll(jobId)
  } catch (e) {
    if (e.status !== 401) job.value = { status: 'error', error: e.message }
  } finally {
    starting.value = false
  }
}

function poll(jobId) {
  clearInterval(timer)
  timer = setInterval(async () => {
    try {
      job.value = await api(`download/${jobId}`)
    } catch (e) {
      job.value = { status: 'error', error: e.message }
    }
    if (['done', 'error'].includes(job.value.status)) {
      clearInterval(timer)
      refreshSession()
      if (job.value.status === 'done') {
        homeVersion.value++ // as recomendações dependem dos downloads
        emit('downloaded', { book: detail.value, job: job.value })
      }
    }
  }, 400)
}

const sizeLabel = (bytes) => (bytes > 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`)
</script>

<template>
  <!-- O livro vive no URL: o voltar do browser fecha-o pelo router, não pelo close-on-back do Vuetify. -->
  <v-dialog v-model="open" max-width="860" :fullscreen="smAndDown" scrollable :close-on-back="false">
    <v-card :aria-label="info?.title" :rounded="smAndDown ? 0 : undefined">
      <v-toolbar color="surface" density="compact">
        <v-spacer />
        <v-btn icon="mdi-close" aria-label="Fechar" @click="open = false" />
      </v-toolbar>

      <v-card-text v-if="loadError" class="text-center py-12" role="alert">
        <p class="mb-4">{{ loadError }}</p>
        <v-btn color="primary" min-width="160" @click="book = { ...book }">Tentar outra vez</v-btn>
      </v-card-text>

      <v-card-text v-else class="pb-6 wrap">
        <div class="layout">
          <div class="cover-col">
            <v-img v-if="info?.cover" :src="info.cover" alt="" :aspect-ratio="2 / 3" cover class="rounded-lg" />
          </div>

          <div class="info">
            <h2 class="text-h5 font-weight-bold mb-1">{{ info?.title }}</h2>
            <div class="text-medium-emphasis mb-4">
              <AuthorLinks :authors="info?.author" /><template v-if="info?.year"> · {{ info.year }}</template>
            </div>

            <template v-if="detail">
              <dl class="facts mb-4">
                <dt>Língua</dt>
                <dd>
                  <v-chip v-if="detail.language" size="small" color="primary" variant="flat" prepend-icon="mdi-translate">
                    {{ detail.language.name }}
                  </v-chip>
                  <span v-else>Desconhecida</span>
                </dd>
                <dt>Formato</dt>
                <dd class="text-uppercase">{{ detail.extension || '—' }}</dd>
                <dt>Tamanho</dt>
                <dd>{{ detail.size || '—' }}</dd>
                <template v-if="detail.publisher"><dt>Editora</dt><dd>{{ detail.publisher }}</dd></template>
                <template v-if="detail.pages"><dt>Páginas</dt><dd>{{ detail.pages }}</dd></template>
              </dl>

              <!-- O botão principal fica sempre no mesmo sítio; o progresso aparece por baixo. -->
              <div class="action">
                <v-btn
                  color="primary"
                  size="large"
                  min-width="240"
                  prepend-icon="mdi-download"
                  :loading="busy"
                  :disabled="job?.status === 'done'"
                  @click="download()"
                >
                  {{ job?.status === 'done' ? 'Descarregado' : `Descarregar ${detail.extension?.toUpperCase() || ''}` }}
                </v-btn>
                <!-- Outras edições (línguas, formatos) só aqui, como opção: o botão principal descarrega esta. -->
                <v-menu v-if="detail.editions.length" location="bottom start">
                  <template #activator="{ props: menu }">
                    <v-btn
                      v-bind="menu"
                      class="square-btn"
                      variant="tonal"
                      size="large"
                      icon="mdi-menu-down"
                      :disabled="busy"
                      :aria-label="`Outras edições (${detail.editions.length})`"
                      :title="`Outras edições (${detail.editions.length})`"
                    />
                  </template>
                  <v-list density="compact" max-width="420" max-height="360">
                    <v-list-subheader>Descarregar outra edição</v-list-subheader>
                    <v-list-item
                      v-for="e in detail.editions"
                      :key="e.id"
                      prepend-icon="mdi-download"
                      :title="[e.language?.name, e.extension?.toUpperCase(), e.size, e.year].filter(Boolean).join(' · ')"
                      :subtitle="e.title !== detail.title ? e.title : undefined"
                      @click="download(e)"
                    />
                  </v-list>
                </v-menu>
                <v-btn
                  class="square-btn"
                  variant="tonal"
                  size="large"
                  :color="liked ? 'primary' : undefined"
                  :icon="liked ? 'mdi-heart' : 'mdi-heart-outline'"
                  :loading="liking"
                  :aria-pressed="liked"
                  :aria-label="liked ? 'Tirar dos gostos' : 'Gosto deste livro'"
                  :title="liked ? 'Tirar dos gostos' : 'Gosto deste livro'"
                  @click="toggleLike"
                />
                <span v-if="session.loggedIn" class="text-caption text-medium-emphasis">
                  {{ session.downloadsToday }}/{{ session.downloadsLimit }} downloads hoje
                </span>
              </div>

              <div class="status mt-3" aria-live="polite">
                <template v-if="busy">
                  <v-progress-linear :model-value="percent ?? undefined" :indeterminate="percent === null" color="primary" height="6" rounded />
                  <div class="text-caption mt-1">
                    {{ job?.status === 'downloading' && job.total ? `${sizeLabel(job.done)} de ${sizeLabel(job.total)}` : 'A preparar o download…' }}
                  </div>
                </template>
                <v-alert v-else-if="job?.status === 'error'" type="error" variant="tonal" density="compact">{{ job.error }}</v-alert>
                <template v-else-if="job?.status === 'done'">
                  <v-alert type="success" variant="tonal" density="compact" class="mb-2">
                    {{ job.reused ? 'Já estava em' : 'Guardado em' }} <strong>~/Books/Booklix/{{ job.file }}</strong> ({{ sizeLabel(job.size) }}){{ job.reused ? '; não gastou nenhum download.' : '.' }}
                  </v-alert>
                  <v-alert v-if="job.languageMatches === false" type="warning" variant="tonal" density="compact">
                    O EPUB diz que está em <strong>{{ job.epubLanguage?.name }}</strong>, não em {{ detail.language?.name }}.
                  </v-alert>
                </template>
              </div>


            </template>

            <div v-else aria-busy="true">
              <v-skeleton-loader type="list-item-two-line, button, paragraph" />
            </div>
          </div>
        </div>

        <!-- Categorias e sinopse a toda a largura, por baixo da capa e da ficha. -->
        <div v-if="detail && (detail.categories.length || detail.synopsis)" class="mt-6">
          <div v-if="detail.categories.length" class="d-flex flex-wrap ga-2">
            <v-chip v-for="c in detail.categories" :key="c" size="small" variant="outlined">{{ c }}</v-chip>
          </div>
          <p v-if="detail.synopsis" class="synopsis mt-4">{{ detail.synopsis }}</p>
        </div>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
/* Depende da largura do diálogo, não da janela: capa à esquerda quando há espaço, centrada quando não há. */
.wrap {
  container-type: inline-size;
}
.layout {
  display: grid;
  grid-template-columns: 220px 1fr;
  gap: 32px;
  align-items: start;
}
.facts {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 6px 16px;
  align-items: center;
}
.facts dt {
  color: var(--muted-fg);
}
.facts dd {
  margin: 0;
}
.action {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.status {
  min-height: 40px;
}
/* Menu de edições e coração com a mesma altura do botão de download (size large = 44 px no Vuetify 4). */
.square-btn {
  height: 44px !important;
  width: 44px !important;
}
.synopsis {
  line-height: 1.6;
  white-space: pre-line;
}
@container (max-width: 560px) {
  .layout {
    grid-template-columns: 1fr;
    gap: 20px;
  }
  .cover-col {
    width: 180px;
    justify-self: center;
  }
}
</style>
