<template>
  <v-snackbar v-model="showRefresh" :timeout="-1" color="primary" location="bottom">
    Versi baru tersedia.
    <template #actions>
      <v-btn variant="text" color="accent" @click="reload">Muat ulang</v-btn>
      <v-btn variant="text" @click="showRefresh = false">Nanti</v-btn>
    </template>
  </v-snackbar>

  <v-snackbar v-model="showOffline" :timeout="4000" color="success" location="bottom">
    Aplikasi siap digunakan offline.
  </v-snackbar>

  <v-snackbar v-model="showInstall" :timeout="-1" color="secondary" location="bottom">
    Pasang WargaKita di perangkat Anda.
    <template #actions>
      <v-btn variant="text" color="accent" @click="install">Pasang</v-btn>
      <v-btn variant="text" @click="dismissInstall">Tutup</v-btn>
    </template>
  </v-snackbar>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { registerSW } from 'virtual:pwa-register'

const showRefresh = ref(false)
const showOffline = ref(false)
const showInstall = ref(false)
let deferredPrompt = null
let updateSW = () => {}

onMounted(() => {
  updateSW = registerSW({
    immediate: true,
    onNeedRefresh() {
      showRefresh.value = true
    },
    onOfflineReady() {
      showOffline.value = true
    },
  })

  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault()
    deferredPrompt = event
    if (!localStorage.getItem('wargakita-pwa-install-dismissed')) {
      showInstall.value = true
    }
  })
})

function reload() {
  updateSW(true)
}

function dismissInstall() {
  showInstall.value = false
  localStorage.setItem('wargakita-pwa-install-dismissed', '1')
}

async function install() {
  if (!deferredPrompt) return
  deferredPrompt.prompt()
  await deferredPrompt.userChoice
  deferredPrompt = null
  showInstall.value = false
}
</script>
