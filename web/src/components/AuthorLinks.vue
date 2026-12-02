<script setup>
import { computed } from 'vue'
import { splitAuthors } from '../lib/authors'

// "Autor A, Autor B" → um link por autor, para a pesquisa filtrada pelos livros desse autor.
const props = defineProps({ authors: { type: String, default: '' } })
const names = computed(() => splitAuthors(props.authors))
</script>

<template>
  <span>
    <template v-for="(name, i) in names" :key="name">
      <router-link
        class="author-link"
        :to="{ name: 'search', query: { q: name, autor: name } }"
        :title="`Ver livros de ${name}`"
      >{{ name }}</router-link><template v-if="i < names.length - 1">, </template>
    </template>
  </span>
</template>

<style scoped>
.author-link {
  color: inherit;
  text-decoration: underline;
  text-decoration-color: rgba(255, 255, 255, 0.35);
  text-underline-offset: 3px;
  border-radius: var(--radius);
}
.author-link:hover {
  text-decoration-color: currentColor;
}
</style>
