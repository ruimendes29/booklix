<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import { check } from '../rules'

// { title, jobId } de um download acabado, { title, file } ou { items: [{ title, file }] } (vários); null fecha.
const sent = defineModel({ type: Object, default: null })

const step = ref('ask') // ask → (usb: copied) | (browser: code → next… → sent)
const done = ref(0) // livros já enviados/copiados
const usb = ref({ connected: false, name: null, kepubify: false })
const key = ref('')
const keyError = ref(null)
const error = ref(null)
const busy = ref(false)
const result = ref(null)
let timer

const items = computed(() => sent.value?.items ?? (sent.value ? [sent.value] : []))
const target = (b) => (b.jobId ? { jobId: b.jobId } : { file: b.file })
const open = computed({ get: () => !!sent.value, set: (v) => !v && (sent.value = null) })
const keyModel = computed({ get: () => key.value, set: (v) => (key.value = (v || '').toUpperCase()) })

async function detect() {
  try {
    usb.value = await api('kobo/usb')
  } catch {
    usb.value = { connected: false }
  }
}

watch(open, (isOpen) => {
  clearInterval(timer)
  if (!isOpen) return
  step.value = 'ask'
  key.value = ''
  keyError.value = error.value = result.value = null
  done.value = 0
  detect()
  // Ligar o cabo com o diálogo aberto muda logo para a cópia por cabo.
  timer = setInterval(() => ['ask', 'code'].includes(step.value) && detect(), 3000)
})
onUnmounted(() => clearInterval(timer))

async function run(fn) {
  busy.value = true
  error.value = null
  try {
    await fn()
  } catch (e) {
    error.value = e.message
    keyError.value = e.fields?.koboKey ?? null
  } finally {
    busy.value = false
  }
}

// Por cabo copia todos de seguida.
const copyUsb = () => run(async () => {
  const files = []
  for (const b of items.value.slice(done.value)) {
    const r = await api('kobo/usb', { body: target(b) })
    files.push(r.file + (r.kepub ? ' (KEPUB)' : ''))
    done.value++
  }
  result.value = { files }
  step.value = 'copied'
})

// Pelo browser, um de cada vez com o mesmo código: o send.djazz.xyz só guarda um ficheiro por código,
// por isso o Rui descarrega no Kobo e só depois se envia o seguinte.
const sendBrowser = () => run(async () => {
  keyError.value = check('koboKey', key.value)
  if (keyError.value) throw new Error(keyError.value)
  result.value = await api('kobo', { body: { ...target(items.value[done.value]), key: key.value } })
  done.value++
  step.value = done.value < items.value.length ? 'next' : 'sent'
})

const eject = () => run(async () => {
  await api('kobo/usb/eject', { body: {} })
  step.value = 'ejected'
})

// Os dois botões do rodapé ficam sempre no mesmo sítio; só mudam o texto e a ação.
const primary = computed(() => {
  if (step.value === 'ask') return usb.value.connected
    ? { label: 'Copiar para o Kobo', icon: 'mdi-usb', action: copyUsb }
    : { label: 'Enviar', icon: 'mdi-send', action: () => (step.value = 'code') }
  if (step.value === 'code') return usb.value.connected
    ? { label: 'Copiar para o Kobo', icon: 'mdi-usb', action: copyUsb }
    : { label: 'Enviar', icon: 'mdi-send', action: sendBrowser }
  if (step.value === 'next') return { label: 'Enviar o seguinte', icon: 'mdi-send', action: sendBrowser }
  if (step.value === 'copied') return { label: 'Ejetar o Kobo', icon: 'mdi-eject', action: eject }
  return { label: 'Fechar', icon: 'mdi-check', action: () => (open.value = false) }
})
const secondary = computed(() => (['ask', 'code', 'next'].includes(step.value) ? 'Agora não' : 'Fechar'))
</script>

<template>
  <v-dialog v-model="open" max-width="480" persistent>
    <v-card class="pa-2">
      <v-card-title class="text-h6 text-wrap">
        {{ step === 'ask' && sent?.jobId ? 'Download concluído. Enviar para o Kobo?' : 'Enviar para o Kobo' }}
      </v-card-title>

      <v-card-text>
        <p v-if="items.length === 1" class="text-medium-emphasis mb-4">{{ items[0].title }}</p>
        <div v-else class="mb-4">
          <p class="text-medium-emphasis mb-1">{{ items.length }} livros{{ done ? ` · ${done} enviado${done > 1 ? 's' : ''}` : '' }}</p>
          <v-progress-linear v-if="done" :model-value="(done / items.length) * 100" color="primary" height="4" rounded />
        </div>

        <template v-if="step === 'ask' || step === 'code'">
          <v-alert v-if="usb.connected" type="info" variant="tonal" density="compact" icon="mdi-usb">
            Kobo ligado por cabo ({{ usb.name }}). {{ items.length > 1 ? 'Os livros são copiados' : 'O livro é copiado' }} diretamente{{ usb.kepubify ? ' em KEPUB' : '' }}.
          </v-alert>
          <template v-else-if="step === 'code'">
            <p class="mb-4">
              No Kobo, abre o browser (Mais → Definições → Beta → Browser), vai a <strong>send.djazz.xyz</strong>
              e escreve aqui o código de 4 letras que aparece.
            </p>
            <v-otp-input
              v-model="keyModel"
              length="4"
              type="text"
              variant="outlined"
              :error="!!keyError"
              autofocus
              aria-label="Código do Kobo"
              @finish="sendBrowser"
            />
            <div v-if="keyError" class="text-error text-caption text-center" role="alert">{{ keyError }}</div>
            <p class="text-caption text-medium-emphasis mt-2">Mantém a página aberta no Kobo até o livro aparecer.</p>
          </template>
          <p v-else class="text-medium-emphasis">
            Sem Kobo ligado por cabo: o envio é pelo browser do Kobo, com um código de 4 letras{{ items.length > 1 ? ', um livro de cada vez' : '' }}.
          </p>
        </template>

        <v-alert v-else-if="step === 'next'" type="success" variant="tonal" density="compact">
          Enviado «{{ items[done - 1].title }}» ({{ done }} de {{ items.length }}). No Kobo, toca em <strong>Download</strong>;
          depois carrega em <strong>Enviar o seguinte</strong> («{{ items[done].title }}»).
        </v-alert>
        <v-alert v-else-if="step === 'copied'" type="success" variant="tonal" density="compact">
          Copiado{{ result.files.length > 1 ? 's' : '' }}: <strong>{{ result.files.join(', ') }}</strong>. Ejeta o Kobo para ele importar {{ result.files.length > 1 ? 'os livros' : 'o livro' }}.
        </v-alert>
        <v-alert v-else-if="step === 'ejected'" type="success" variant="tonal" density="compact">
          Kobo ejetado. Já podes desligar o cabo; o livro aparece na biblioteca.
        </v-alert>
        <v-alert v-else-if="step === 'sent'" type="success" variant="tonal" density="compact">
          Enviado. No Kobo, toca em <strong>Download</strong> na página do send.djazz.xyz.
        </v-alert>

        <v-alert v-if="error && !keyError" type="error" variant="tonal" density="compact" class="mt-3" role="alert">{{ error }}</v-alert>
      </v-card-text>

      <v-card-actions class="justify-end ga-2 px-4 pb-4">
        <v-btn variant="text" min-width="140" :disabled="busy" @click="open = false">{{ secondary }}</v-btn>
        <v-btn color="primary" variant="flat" min-width="180" :prepend-icon="primary.icon" :loading="busy" @click="primary.action">
          {{ primary.label }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>
