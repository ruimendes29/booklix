<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { checkVpn, vpn } from '../api'

const checking = ref(false)
let timer

async function recheck() {
  checking.value = true
  await checkVpn()
  checking.value = false
}

onMounted(() => {
  recheck()
  timer = setInterval(checkVpn, 5000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <slot v-if="vpn.ok" />
  <v-overlay
    :model-value="vpn.ok === false"
    persistent
    class="align-center justify-center"
    scrim="black"
    :opacity="0.92"
  >
    <v-card max-width="440" class="pa-6 text-center" role="alertdialog" aria-labelledby="vpn-title">
      <v-icon icon="mdi-shield-off-outline" size="56" color="primary" class="mb-4" />
      <h2 id="vpn-title" class="text-h5 mb-2">Liga a VPN</h2>
      <p class="text-medium-emphasis mb-6">{{ vpn.error }}</p>
      <v-btn color="primary" size="large" min-width="200" :loading="checking" @click="recheck">
        Verificar outra vez
      </v-btn>
    </v-card>
  </v-overlay>
  <div v-if="vpn.ok === null" class="d-flex fill-height align-center justify-center">
    <v-progress-circular indeterminate color="primary" />
  </div>
</template>
