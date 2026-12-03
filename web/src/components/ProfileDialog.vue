<script setup>
import { ref, watch } from 'vue'
import { api, ApiError } from '../api'
import { AVATARS } from '../lib/avatars'
import { rule } from '../rules'

// v-model: null (fechado), {} (novo perfil) ou o perfil a editar.
const target = defineModel({ type: Object, default: null })
const props = defineProps({ canDelete: Boolean })
const emit = defineEmits(['saved'])

const form = ref(null)
const name = ref('')
const avatarId = ref(AVATARS[0].id)
const busy = ref(false)
const error = ref(null)
const fieldErrors = ref({})
const confirming = ref(false)

watch(target, (t) => {
  if (!t) return
  name.value = t.name ?? ''
  avatarId.value = t.avatar ?? AVATARS[0].id
  error.value = null
  fieldErrors.value = {}
  confirming.value = false
})

async function run(fn) {
  busy.value = true
  error.value = null
  try {
    await fn()
    emit('saved')
    target.value = null
  } catch (e) {
    error.value = e.message
    if (e instanceof ApiError && e.fields) fieldErrors.value = e.fields
  } finally {
    busy.value = false
  }
}

async function save() {
  if (!(await form.value.validate()).valid) return
  const body = { name: name.value, avatar: avatarId.value }
  await run(() => api(target.value.id ? `profiles/${target.value.id}` : 'profiles', { body }))
}

const remove = () => run(() => api(`profiles/${target.value.id}/delete`, { body: {} }))
</script>

<template>
  <v-dialog :model-value="!!target" max-width="520" @update:model-value="(v) => !v && (target = null)">
    <v-card class="pa-2">
      <v-card-title class="text-h6">{{ target?.id ? 'Editar perfil' : 'Novo perfil' }}</v-card-title>
      <v-card-text>
        <v-form ref="form" @submit.prevent="save">
          <v-text-field
            v-model="name"
            label="Nome"
            variant="outlined"
            autocomplete="off"
            autofocus
            :rules="[rule('profileName')]"
            :error-messages="fieldErrors.profileName"
          />
          <p class="text-body-2 text-medium-emphasis mb-2" id="avatar-label">Avatar</p>
          <div class="avatars" role="radiogroup" aria-labelledby="avatar-label">
            <v-btn
              v-for="a in AVATARS"
              :key="a.id"
              role="radio"
              :aria-checked="avatarId === a.id"
              :aria-label="a.id"
              class="avatar-choice"
              :class="{ chosen: avatarId === a.id }"
              :color="a.color"
              variant="flat"
              height="56"
              width="56"
              min-width="56"
              @click="avatarId = a.id"
            >
              <v-icon :icon="a.icon" size="32" color="white" />
            </v-btn>
          </div>
          <v-alert v-if="error" type="error" variant="tonal" density="compact" class="mt-4">{{ error }}</v-alert>
          <v-alert v-if="confirming" type="warning" variant="tonal" density="compact" class="mt-4">
            Os gostos, o Kobo e as recomendações deste perfil são apagados. Os ficheiros dos livros ficam na pasta.
          </v-alert>
          <div class="d-flex ga-2 mt-4">
            <v-btn
              v-if="target?.id && props.canDelete"
              variant="text"
              color="error"
              min-width="140"
              :disabled="busy"
              @click="confirming ? remove() : (confirming = true)"
            >
              {{ confirming ? 'Sim, apagar' : 'Apagar perfil' }}
            </v-btn>
            <v-spacer />
            <v-btn variant="text" min-width="120" :disabled="busy" @click="target = null">Cancelar</v-btn>
            <v-btn type="submit" color="primary" variant="flat" min-width="120" :loading="busy">Guardar</v-btn>
          </div>
        </v-form>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.avatars {
  display: grid;
  grid-template-columns: repeat(auto-fill, 56px);
  gap: 12px;
}
.avatar-choice {
  outline: 3px solid transparent;
  outline-offset: 2px;
  transition: outline-color 0.15s var(--ease);
}
.avatar-choice.chosen {
  outline-color: rgb(var(--v-theme-on-surface));
}
</style>
