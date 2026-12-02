<script setup>
import AuthorLinks from './AuthorLinks.vue'
defineProps({ book: { type: Object, required: true } })
defineEmits(['open'])
</script>

<template>
  <section class="hero" aria-label="Em destaque">
    <div class="backdrop" :style="book.cover ? { backgroundImage: `url(${book.cover})` } : {}" aria-hidden="true" />
    <div class="content">
      <v-img v-if="book.cover" :src="book.cover" alt="" class="hero-cover rounded-lg elevation-12" :aspect-ratio="2 / 3" cover />
      <div class="text">
        <div class="eyebrow">{{ book.reason ? 'Recomendado para ti' : 'Em destaque' }}</div>
        <h1 class="hero-title">{{ book.title }}</h1>
        <div class="byline"><AuthorLinks :authors="book.author" /><template v-if="book.year"> · {{ book.year }}</template></div>
        <div class="chips">
          <v-chip v-if="book.language" size="small" prepend-icon="mdi-translate" variant="tonal">{{ book.language.name }}</v-chip>
          <v-chip v-if="book.extension" size="small" variant="tonal" class="text-uppercase">{{ book.extension }}</v-chip>
          <v-chip v-if="book.size" size="small" variant="tonal">{{ book.size }}</v-chip>
        </div>
        <p v-if="book.reason" class="reason"><v-icon icon="mdi-creation" size="16" class="mr-1" aria-hidden="true" />{{ book.reason }}</p>
        <p class="synopsis">{{ book.synopsis }}</p>
        <v-btn color="primary" size="large" prepend-icon="mdi-book-open-variant" min-width="180" @click="$emit('open', book)">
          Ver livro
        </v-btn>
      </div>
    </div>
  </section>
</template>

<style scoped>
.hero {
  position: relative;
  overflow: hidden;
  min-height: 420px;
  display: flex;
  align-items: flex-end;
  margin-bottom: 16px;
}
.backdrop {
  position: absolute;
  inset: -40px;
  background-size: cover;
  background-position: center;
  filter: blur(40px) brightness(0.45);
  transform: scale(1.1);
}
.backdrop::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(to bottom, transparent 40%, #000 95%);
}
.content {
  position: relative;
  display: flex;
  gap: 32px;
  align-items: center; /* capa centrada na vertical com o texto */
  padding: 48px 16px 24px;
  max-width: 1100px;
}
.hero-cover {
  width: 200px;
  flex: 0 0 200px;
}
.eyebrow {
  color: rgb(var(--v-theme-primary));
  font-weight: 700;
  font-size: 0.8125rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.hero-title {
  font-size: clamp(1.75rem, 4vw, 3rem);
  font-weight: 800;
  line-height: 1.1;
  margin: 4px 0 8px;
}
.byline {
  color: #cbd5e1;
  margin-bottom: 12px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.reason {
  color: #fda4af;
  font-weight: 600;
  margin-bottom: 8px;
}
.synopsis {
  max-width: 62ch;
  line-height: 1.5;
  color: #e2e8f0;
  margin-bottom: 20px;
}
@media (max-width: 700px) {
  .hero-cover { display: none; }
  .content { padding-top: 96px; }
}
</style>
