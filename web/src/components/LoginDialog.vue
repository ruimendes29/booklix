<script setup>
import { ref, watch } from 'vue'
import { api, session } from '../api'
import { rule } from '../rules'

const form = ref(null)
const email = ref('')
const password = ref('')
const show = ref(false)
const loading = ref(false)
const error = ref(null)
const fieldErrors = ref({})

watch(() => session.prompt, (open) => {
  if (open) {
    password.value = ''
    error.value = null
    fieldErrors.value = {}
  }
})

async function submit() {
  if (!(await form.value.validate()).valid) return
  loading.value = true
  error.value = null
  fieldErrors.value = {}
  try {
    Object.assign(session, await api('login', { body: { email: email.value, password: password.value } }), { prompt: false })
  } catch (e) {
    error.value = e.message
    fieldErrors.value = e.fields ?? {}
  } finally {
    password.value = ''
    loading.value = false
  }
}
</script>

<template>
  <v-dialog v-model="session.prompt" max-width="420">
    <v-card class="pa-2">
      <v-card-title class="text-h6">Entrar na Z-Library</v-card-title>
      <v-card-text>
        <p class="text-medium-emphasis mb-4">
          A pesquisa e os downloads precisam de sessão. A palavra-passe vai só para a Z-Library, através da VPN, e não é guardada.
        </p>
        <v-form ref="form" @submit.prevent="submit">
          <v-text-field
            v-model="email"
            label="Email"
            type="email"
            variant="outlined"
            autocomplete="username"
            :rules="[rule('email')]"
            :error-messages="fieldErrors.email"
            class="mb-2"
          />
          <v-text-field
            v-model="password"
            label="Palavra-passe"
            variant="outlined"
            :type="show ? 'text' : 'password'"
            autocomplete="current-password"
            :rules="[rule('password')]"
            :error-messages="fieldErrors.password"
            :append-inner-icon="show ? 'mdi-eye-off' : 'mdi-eye'"
            @click:append-inner="show = !show"
          />
          <v-alert v-if="error" type="error" variant="tonal" density="compact" class="mt-2" role="alert">{{ error }}</v-alert>
          <div class="d-flex justify-end ga-2 mt-4">
            <v-btn variant="text" min-width="100" @click="session.prompt = false">Cancelar</v-btn>
            <v-btn type="submit" color="primary" min-width="100" :loading="loading">Entrar</v-btn>
          </div>
        </v-form>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>
