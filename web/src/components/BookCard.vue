<script setup>
import AuthorLinks from './AuthorLinks.vue'

defineProps({ book: { type: Object, required: true } })
defineEmits(['open'])
</script>

<template>
  <!-- O botão abre o livro (capa + título); o autor fica fora dele porque é um link (link dentro de botão não é válido). -->
  <div class="book-card" :title="book.reason || undefined">
    <button
      class="open"
      type="button"
      :aria-label="`${book.title}, ${book.author}${book.language ? ', ' + book.language.name : ''}${book.reason ? '. ' + book.reason : ''}`"
      @click="$emit('open', book)"
    >
      <div class="cover">
        <v-img v-if="book.cover" :src="book.cover" :alt="''" cover :aspect-ratio="2 / 3" class="rounded-lg" />
        <div v-else class="cover-fallback rounded-lg">
          <span>{{ book.title }}</span>
        </div>
        <div class="badges">
          <v-chip v-if="book.language" size="x-small" variant="flat" color="black" class="font-weight-bold" :title="book.language.name">
            {{ book.language.code }}
          </v-chip>
          <v-chip v-if="book.extension" size="x-small" variant="flat" color="primary" class="text-uppercase">
            {{ book.extension }}
          </v-chip>
        </div>
      </div>
      <div class="title">{{ book.title }}</div>
    </button>
    <div class="author"><AuthorLinks :authors="book.author" /></div>
    <div v-if="book.editions > 1" class="editions">{{ book.editions }} edições</div>
    <div v-if="book.reason" class="reason">{{ book.reason }}</div>
  </div>
</template>

<style scoped>
.book-card {
  width: var(--card-w, 150px);
  transition: transform 200ms var(--ease);
}
/* Só transform: os vizinhos não mudam de sítio. */
.book-card:hover,
.book-card:has(.open:focus-visible) {
  transform: scale(1.06);
}
.open {
  display: block;
  width: 100%;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  text-align: left;
  cursor: pointer;
  border-radius: var(--radius);
}
.cover {
  position: relative;
  aspect-ratio: 2 / 3;
  background: rgb(var(--v-theme-surface-variant));
  border-radius: var(--radius);
}
.cover-fallback {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 12px;
  font-weight: 600;
  text-align: center;
}
.badges {
  position: absolute;
  top: 6px;
  left: 6px;
  display: flex;
  gap: 4px;
}
.title {
  padding: 8px 2px 0;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.3;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.reason {
  padding: 0 2px;
  font-size: 0.75rem;
  color: #fda4af;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-top: 2px;
}
.editions {
  padding: 0 2px;
  font-size: 0.75rem;
  color: var(--muted-fg);
}
.author {
  padding: 0 2px;
  font-size: 0.8125rem;
  color: var(--muted-fg);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
