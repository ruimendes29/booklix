<script setup>
import { onMounted, ref } from 'vue'
import { loadProfiles, profile, selectProfile } from '../api'
import { avatar } from '../lib/avatars'
import ProfileDialog from './ProfileDialog.vue'

// Ecrã "Quem está a ler?": escolher, criar e (em "Gerir perfis") editar ou apagar perfis.
const managing = ref(false)
const editing = ref(null)
const error = ref(null)

async function load() {
  error.value = null
  try {
    await loadProfiles()
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)

const pick = (p) => (managing.value ? (editing.value = p) : selectProfile(p.id))
</script>

<template>
  <div class="picker">
    <!-- Nada até a lista chegar: com um perfil já escolhido o ecrã nem chega a aparecer. -->
    <h1 v-if="profile.list" class="text-h4 font-weight-bold mb-8">Quem está a ler?</h1>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-6" max-width="520">{{ error }}</v-alert>
    <div class="tiles">
      <button v-for="p in profile.list ?? []" :key="p.id" class="tile" type="button" @click="pick(p)">
        <span class="face" :style="{ background: avatar(p.avatar).color }">
          <v-icon :icon="avatar(p.avatar).icon" size="64" color="white" aria-hidden="true" />
          <span v-if="managing" class="edit"><v-icon icon="mdi-pencil" size="36" aria-hidden="true" /></span>
        </span>
        <span class="name">{{ p.name }}</span>
        <span v-if="managing" class="sr-only">(editar)</span>
      </button>
      <button v-if="profile.list" class="tile" type="button" @click="editing = {}">
        <span class="face add"><v-icon icon="mdi-plus" size="64" aria-hidden="true" /></span>
        <span class="name">Adicionar perfil</span>
      </button>
    </div>
    <v-btn v-if="profile.list" class="mt-10" variant="outlined" min-width="180" @click="managing = !managing">
      {{ managing ? 'Concluído' : 'Gerir perfis' }}
    </v-btn>
    <ProfileDialog v-model="editing" :can-delete="(profile.list?.length ?? 0) > 1" @saved="load" />
  </div>
</template>

<style scoped>
.picker {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 64px);
  padding: 32px 16px;
  text-align: center;
}
.tiles {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 24px;
  max-width: 760px;
}
.tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  width: 128px;
  background: none;
  border: 0;
  color: var(--muted-fg);
  cursor: pointer;
  border-radius: var(--radius);
  transition: color 0.15s var(--ease);
}
.tile:hover,
.tile:focus-visible {
  color: rgb(var(--v-theme-on-surface));
}
.face {
  position: relative;
  display: grid;
  place-items: center;
  width: 128px;
  height: 128px;
  border-radius: var(--radius);
  outline: 3px solid transparent;
  outline-offset: 2px;
  transition: outline-color 0.15s var(--ease);
}
.tile:hover .face {
  outline-color: rgb(var(--v-theme-on-surface));
}
.face.add {
  background: rgb(var(--v-theme-surface-variant));
}
.edit {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  border-radius: var(--radius);
  background: rgba(0, 0, 0, 0.55);
}
.name {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
@media (max-width: 480px) {
  .tile,
  .face {
    width: 96px;
  }
  .face {
    height: 96px;
  }
}
</style>
