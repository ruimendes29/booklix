<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BookDialog from './components/BookDialog.vue'
import GeminiDialog from './components/GeminiDialog.vue'
import KoboDialog from './components/KoboDialog.vue'
import LoginDialog from './components/LoginDialog.vue'
import SearchBar from './components/SearchBar.vue'
import VpnGate from './components/VpnGate.vue'
import { canGoBack } from './router'
import { api, refreshSession, session, vpn } from './api'

const route = useRoute()
const router = useRouter()
const toKobo = ref(null)
const geminiOpen = ref(false)

// Pesquisa: o texto vive no URL. Primeira letra abre a página de pesquisa (entra no histórico); o resto só a atualiza.
const query = computed({
  get: () => (route.name === 'search' ? String(route.query.q || '') : ''),
  set: (q) => {
    if (!q) {
      if (route.name === 'search') router.push({ name: 'home' })
    } else if (route.name === 'search') {
      router.replace({ query: { ...route.query, q } })
    } else {
      router.push({ name: 'search', query: { q } })
    }
  },
})

// Livro aberto = ?livro=id-hash no URL, por isso o voltar fecha-o como no browser.
const cards = new Map()
const selected = computed({
  get: () => {
    const key = route.query.livro
    if (!key || !/^\d+-[0-9a-f]+$/.test(key)) return null
    if (!cards.has(key)) {
      const [id, hash] = key.split('-')
      cards.set(key, { id: Number(id), hash })
    }
    return cards.get(key)
  },
  set: (book) => {
    if (book) {
      const key = `${book.id}-${book.hash}`
      cards.set(key, book)
      router.push({ query: { ...route.query, livro: key } })
    } else if (window.history.state?.back) {
      router.back()
    } else {
      const { livro, ...rest } = route.query
      router.replace({ query: rest })
    }
  },
})

onMounted(refreshSession)
watch(() => vpn.ok, (ok) => ok && refreshSession())

async function logout() {
  Object.assign(session, await api('logout', { body: {} }))
}
</script>

<template>
  <v-app>
    <v-app-bar flat color="background" height="64">
      <!-- Todos os elementos com 40 px de altura, o mesmo raio e o mesmo espaço entre eles. -->
      <div class="header">
        <router-link :to="{ name: 'home' }" class="logo" aria-label="Ir para o início">zlib</router-link>
        <SearchBar v-if="vpn.ok" v-model="query" class="search" />
        <span class="grow" />
        <v-chip
          v-if="vpn.ok && session.loggedIn"
          class="h-item downloads"
          variant="tonal"
          prepend-icon="mdi-download"
          :aria-label="`Downloads hoje: ${session.downloadsToday} de ${session.downloadsLimit}`"
        >
          {{ session.downloadsToday ?? '–' }}/{{ session.downloadsLimit ?? '–' }}
        </v-chip>
        <v-chip
          class="h-item"
          :color="vpn.ok ? 'success' : 'error'"
          variant="tonal"
          :aria-label="vpn.ok ? `VPN ligada (${vpn.interface})` : 'Sem VPN'"
          :title="vpn.ok ? `VPN ligada (${vpn.interface})` : 'Sem VPN'"
        >
          <v-icon :icon="vpn.ok ? 'mdi-shield-check' : 'mdi-shield-off'" aria-hidden="true" />
          <span class="collapsible">{{ vpn.ok ? `VPN (${vpn.interface})` : 'Sem VPN' }}</span>
        </v-chip>
        <!-- Avatar sempre no extremo direito, mesmo tamanho com ou sem sessão. -->
        <v-menu location="bottom end">
          <template #activator="{ props }">
            <v-btn v-bind="props" class="h-item avatar-btn" variant="text" :aria-label="session.loggedIn ? 'Conta Z-Library' : 'Conta (sem sessão)'">
              <v-avatar :color="session.loggedIn ? 'primary' : 'surface-variant'" size="40">
                <v-icon :icon="session.loggedIn ? 'mdi-account' : 'mdi-account-outline'" />
              </v-avatar>
            </v-btn>
          </template>
          <v-list density="compact" min-width="240">
            <v-list-item
              v-if="session.loggedIn"
              title="Sessão Z-Library"
              :subtitle="`${session.downloadsToday ?? '–'} de ${session.downloadsLimit ?? '–'} downloads hoje`"
            />
            <v-list-item v-else prepend-icon="mdi-login" title="Entrar na Z-Library" @click="session.prompt = true" />
            <v-divider />
            <v-list-item prepend-icon="mdi-bookshelf" title="A minha biblioteca" subtitle="Descarregados, gostos e Kobo" :to="{ name: 'library' }" />
            <v-list-item prepend-icon="mdi-creation" title="Recomendações (Gemini)" @click="geminiOpen = true" />
            <template v-if="session.loggedIn">
              <v-divider />
              <v-list-item prepend-icon="mdi-logout" title="Sair" @click="logout" />
            </template>
          </v-list>
        </v-menu>
      </div>
    </v-app-bar>
    <v-main>
      <!-- Subheader só quando há uma página anterior dentro da app; o botão é o voltar do browser. -->
      <div v-if="canGoBack" class="subheader">
        <v-btn variant="text" prepend-icon="mdi-arrow-left" min-width="104" @click="router.back()">Voltar</v-btn>
        <span class="text-medium-emphasis">{{ route.meta.title }}</span>
      </div>
      <VpnGate>
        <router-view v-slot="{ Component }">
          <keep-alive>
            <component :is="Component" @open="selected = $event" @send="toKobo = $event" />
          </keep-alive>
        </router-view>
      </VpnGate>
    </v-main>
    <BookDialog v-model="selected" @downloaded="toKobo = { title: $event.book.title, jobId: $event.job.id }" />
    <KoboDialog v-model="toKobo" />
    <LoginDialog />
    <GeminiDialog v-model="geminiOpen" />
  </v-app>
</template>

<style scoped>
.header {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 0 16px;
}
.logo {
  text-decoration: none;
  border-radius: var(--radius);
  font-weight: 900;
  font-size: 1.25rem;
  color: rgb(var(--v-theme-primary));
}
.search {
  flex: 0 1 420px;
  min-width: 0;
}
.grow {
  flex: 1 1 0;
}
.h-item {
  height: 40px !important;
  flex-shrink: 0;
}
.h-item.v-chip {
  gap: 6px;
}
.subheader {
  position: sticky;
  top: 64px;
  z-index: 5;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 48px;
  padding: 0 16px;
  background: rgb(var(--v-theme-background));
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.avatar-btn {
  min-width: 40px !important;
  width: 40px;
  padding: 0 !important;
}
/* Em ecrãs pequenos o selo da VPN fica só com o ícone e o contador passa a viver só no menu do avatar. */
@media (max-width: 700px) {
  .collapsible,
  .downloads {
    display: none !important;
  }
}
</style>
