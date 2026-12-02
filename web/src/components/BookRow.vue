<script setup>
import BookCard from './BookCard.vue'

defineProps({
  title: { type: String, required: true },
  books: { type: Array, required: true },
  row: { type: Number, required: true },
})
defineEmits(['open'])
</script>

<template>
  <section class="book-row" :aria-label="title">
    <h2 class="row-title">{{ title }}</h2>
    <!-- Setas sempre visíveis (desativadas sem scroll): todas as filas começam no mesmo x, com poucos ou muitos livros. -->
    <v-slide-group show-arrows="always" class="row-slider">
      <v-slide-group-item v-for="(book, col) in books" :key="book.id">
        <div class="slot" :data-row="row" :data-col="col">
          <BookCard :book="book" @open="$emit('open', $event)" />
        </div>
      </v-slide-group-item>
    </v-slide-group>
  </section>
</template>

<style scoped>
.book-row {
  margin-bottom: 28px;
}
.row-title {
  font-size: 1.25rem;
  font-weight: 700;
  margin: 0 0 8px 16px;
}
/* Espaço para o cartão crescer sem ser cortado. */
.slot {
  padding: 14px 8px;
}
</style>
