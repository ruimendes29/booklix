<script setup>
import { ref, watch } from 'vue'

// Pesquisa ao escrever: debounce de 150 ms; limpar aplica logo; lupa passa a cruz; Escape limpa.
const model = defineModel({ type: String, default: '' })
const text = ref(model.value)
let timer

watch(text, (v) => {
  clearTimeout(timer)
  if (!v.trim()) {
    model.value = ''
    return
  }
  timer = setTimeout(() => (model.value = v.trim()), 150)
})

// O valor também muda de fora (voltar no browser): o campo acompanha.
watch(model, (v) => {
  if ((v || '') !== text.value.trim()) text.value = v || ''
})

function clear() {
  text.value = ''
}
</script>

<template>
  <div class="search-bar">
    <v-text-field
      v-model="text"
      type="search"
      placeholder="Pesquisar livros, autores…"
      aria-label="Pesquisar livros"
      density="compact"
      variant="solo-filled"
      flat
      hide-details
      maxlength="200"
      @keydown.esc="clear"
    >
      <template #append-inner>
        <span class="icon-slot">
          <v-btn v-if="text" icon="mdi-close" size="small" variant="text" aria-label="Limpar pesquisa" @click="clear" />
          <v-icon v-else icon="mdi-magnify" aria-hidden="true" />
        </span>
      </template>
    </v-text-field>
  </div>
</template>

<style scoped>
.search-bar {
  width: 100%;
}
/* Lupa e cruz ocupam o mesmo espaço: nada salta quando se escreve. */
.icon-slot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
}
.search-bar :deep(input::-webkit-search-cancel-button) {
  display: none;
}
</style>
