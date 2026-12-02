<script setup>
defineOptions({ name: 'HomeView' })
import { nextTick, onActivated, onMounted, ref } from 'vue'
import { api, homeVersion } from '../api'
import BookRow from '../components/BookRow.vue'
import HeroBanner from '../components/HeroBanner.vue'

const emit = defineEmits(['open'])
const home = ref(null)
const error = ref(null)
const loading = ref(false)

async function load() {
  loading.value = true
  error.value = null
  try {
    home.value = await api('home')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
onMounted(load)
// Ao voltar à página inicial, recarrega só se algo mudou entretanto.
let seen = homeVersion.value
onActivated(() => {
  if (seen !== homeVersion.value) {
    seen = homeVersion.value
    load()
  }
})

// Setas: ←/→ dentro da fila, ↑/↓ para a mesma posição na fila ao lado.
const MOVES = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }
async function onKey(e) {
  const slot = e.target.closest?.('.slot')
  const move = MOVES[e.key]
  if (!slot || !move) return
  const row = +slot.dataset.row + move[0]
  const rowLen = home.value?.rows[row]?.books.length
  if (!rowLen) return
  e.preventDefault()
  const col = Math.min(Math.max(+slot.dataset.col + move[1], 0), rowLen - 1)
  await nextTick()
  const target = document.querySelector(`.slot[data-row="${row}"][data-col="${col}"] button`)
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' })
}
</script>

<template>
  <div @keydown="onKey">
    <template v-if="home">
      <HeroBanner v-if="home.featured" :book="home.featured" @open="emit('open', $event)" />
      <BookRow
        v-for="(r, i) in home.rows"
        :key="r.title"
        :title="r.title"
        :books="r.books"
        :row="i"
        @open="emit('open', $event)"
      />
    </template>

    <div v-else-if="error" class="d-flex flex-column align-center pa-12 text-center" role="alert">
      <v-icon icon="mdi-cloud-alert-outline" size="48" color="error" class="mb-3" />
      <p class="mb-4">{{ error }}</p>
      <v-btn color="primary" min-width="180" :loading="loading" @click="load">Tentar outra vez</v-btn>
    </div>

    <div v-else aria-busy="true" aria-label="A carregar">
      <v-skeleton-loader type="image" height="420" class="mb-6" />
      <div v-for="n in 3" :key="n" class="d-flex ga-4 px-4 mb-8 overflow-hidden">
        <v-skeleton-loader v-for="m in 8" :key="m" type="image" width="150" height="225" class="flex-shrink-0" />
      </div>
    </div>
  </div>
</template>
