<script setup>
import { computed } from 'vue'
import AuthorLinks from './AuthorLinks.vue'

// Lista de livros da biblioteca (descarregados, gostos, Kobo): capa, título, detalhes, seleção de vários
// e ações. O que muda entre separadores vai nos slots `actions` (por livro) e `bulk` (selecionados).
const props = defineProps({
  // [{ key, title, author (link para os livros do autor), meta (resto dos detalhes), cover, chip: { text, color } }]
  items: { type: Array, required: true },
})
const selected = defineModel('selected', { type: Array, default: () => [] })

const selectedItems = computed(() => props.items.filter((b) => selected.value.includes(b.key)))
const all = computed({
  get: () => props.items.length > 0 && selected.value.length === props.items.length,
  set: (v) => (selected.value = v ? props.items.map((b) => b.key) : []),
})
const some = computed(() => selected.value.length > 0 && !all.value)

function toggle(key, on) {
  selected.value = on ? [...selected.value, key] : selected.value.filter((k) => k !== key)
}
</script>

<template>
  <div>
    <!-- Barra de seleção sempre visível: as ações não mudam de sítio, só ficam ativas com livros escolhidos. -->
    <div class="bulk">
      <v-checkbox-btn v-model="all" :indeterminate="some" aria-label="Selecionar todos" />
      <span class="text-medium-emphasis count">{{ selected.length ? `${selected.length} selecionado${selected.length > 1 ? 's' : ''}` : `${items.length} livro${items.length === 1 ? '' : 's'}` }}</span>
      <v-spacer />
      <slot name="bulk" :items="selectedItems" />
    </div>

    <ul class="book-list">
      <li v-for="b in items" :key="b.key" class="book" :class="{ selected: selected.includes(b.key) }">
        <!-- Envolvido num div: o v-checkbox-btn traz uma grid-area própria que baralhava a grelha da linha. -->
        <div><v-checkbox-btn :model-value="selected.includes(b.key)" :aria-label="`Selecionar ${b.title}`" @update:model-value="toggle(b.key, $event)" /></div>
        <div class="cover">
          <v-img v-if="b.cover" :src="b.cover" alt="" cover :aspect-ratio="2 / 3" class="rounded-lg">
            <template #error><div class="cover-fallback rounded-lg"><v-icon icon="mdi-book-outline" /></div></template>
          </v-img>
          <div v-else class="cover-fallback rounded-lg"><v-icon icon="mdi-book-outline" /></div>
        </div>
        <div class="info">
          <div class="font-weight-bold">{{ b.title }}</div>
          <div class="text-medium-emphasis text-body-2">
            <AuthorLinks v-if="b.author" :authors="b.author" /><template v-if="b.author && b.meta"> · </template>{{ b.meta }}
          </div>
          <v-chip v-if="b.chip" size="small" :color="b.chip.color" variant="tonal" class="mt-1">{{ b.chip.text }}</v-chip>
        </div>
        <div class="actions">
          <slot name="actions" :item="b" />
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.bulk {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 8px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.count {
  min-width: 120px;
}
.book-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.book {
  display: grid;
  grid-template-columns: 40px 56px 1fr auto;
  gap: 16px;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.book.selected {
  background: rgba(225, 29, 72, 0.08);
}
.cover {
  width: 56px;
}
.cover-fallback {
  aspect-ratio: 2 / 3;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgb(var(--v-theme-surface-variant));
}
.actions {
  display: flex;
  gap: 8px;
}
/* Todos os botões das linhas e da barra com 40 px (como no header); os de ícone são quadrados. */
.actions :deep(.v-btn),
.bulk :deep(.v-btn) {
  height: 40px !important;
}
.actions :deep(.v-btn--icon) {
  width: 40px !important;
}
@media (max-width: 600px) {
  .book {
    grid-template-columns: 40px 56px 1fr;
  }
  .actions {
    grid-column: 3;
  }
}
</style>
