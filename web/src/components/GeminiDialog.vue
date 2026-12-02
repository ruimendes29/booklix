<script setup>
import { ref, watch } from 'vue'
import { api, homeVersion } from '../api'
import { rule } from '../rules'

const open = defineModel({ type: Boolean, default: false })
const configured = ref(false)
const key = ref('')
const show = ref(false)
const form = ref(null)
const busy = ref(false)
const error = ref(null)

watch(open, async (o) => {
  if (!o) return
  key.value = ''
  error.value = null
  configured.value = (await api('gemini')).configured
})

async function save() {
  if (!(await form.value.validate()).valid) return
  busy.value = true
  error.value = null
  try {
    configured.value = (await api('gemini', { body: { geminiKey: key.value } })).configured
    key.value = ''
    homeVersion.value++
    open.value = false
  } catch (e) {
    error.value = e.fields?.geminiKey ?? e.message
  } finally {
    busy.value = false
  }
}

async function remove() {
  busy.value = true
  try {
    configured.value = (await api('gemini/clear', { body: {} })).configured
    homeVersion.value++
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <v-dialog v-model="open" max-width="520">
    <v-card class="pa-2">
      <v-card-title class="text-h6 text-wrap">Recomendações com o Gemini</v-card-title>
      <v-card-text>
        <p class="mb-3">
          O Gemini escolhe o livro em destaque e a fila "Recomendados para ti" a partir dos livros que descarregaste e dos mais populares.
          Usa uma chave da API do Gemini (cria-a em <strong>aistudio.google.com/apikey</strong>).
        </p>
        <v-alert type="warning" variant="tonal" density="compact" class="mb-4">
          Os títulos e autores dos livros que descarregaste vão para a Google, ligados à conta dessa chave.
          A VPN esconde o teu IP, mas não esta ligação. Para mais anonimato, usa uma conta Google criada só para isto.
        </v-alert>
        <v-chip :color="configured ? 'success' : undefined" variant="tonal" class="mb-4" :prepend-icon="configured ? 'mdi-check' : 'mdi-key-outline'">
          {{ configured ? 'Chave guardada no Keychain' : 'Sem chave: destaque e filas só pela popularidade' }}
        </v-chip>
        <v-form ref="form" @submit.prevent="save">
          <v-text-field
            v-model="key"
            :label="configured ? 'Nova chave da API (substitui a atual)' : 'Chave da API do Gemini'"
            variant="outlined"
            :type="show ? 'text' : 'password'"
            autocomplete="off"
            :rules="[rule('geminiKey')]"
            :error-messages="error"
            :append-inner-icon="show ? 'mdi-eye-off' : 'mdi-eye'"
            @click:append-inner="show = !show"
          />
          <div class="d-flex justify-end ga-2 mt-2">
            <v-btn v-if="configured" variant="text" color="error" min-width="120" :disabled="busy" @click="remove">Remover</v-btn>
            <v-spacer />
            <v-btn variant="text" min-width="120" @click="open = false">Fechar</v-btn>
            <v-btn type="submit" color="primary" variant="flat" min-width="120" :loading="busy">Guardar</v-btn>
          </div>
        </v-form>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>
