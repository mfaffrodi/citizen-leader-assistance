<template>
  <v-container>
    <v-card v-if="isAdminConfig" class="pa-4 mb-4">
      <v-card-title>Google Maps API</v-card-title>
      <v-card-text>
        <v-alert type="info" class="mb-4" density="compact">
          Aktifkan <strong>Maps JavaScript API</strong> di Google Cloud Console, lalu masukkan API key di bawah.
          Tab Google Maps di form KK dan halaman Peta akan tersedia setelah disimpan.
        </v-alert>
        <v-text-field
          v-model="gmapsApiKey"
          label="Google Maps API Key"
          type="password"
          autocomplete="off"
          name="wk-gmaps-api-key"
          prepend-inner-icon="mdi-google-maps"
          hint="Kosongkan lalu simpan untuk menonaktifkan Google Maps"
          persistent-hint
        />
        <v-btn color="primary" :loading="savingGmaps" class="mt-2" @click="saveGmaps">Simpan API Key</v-btn>
      </v-card-text>
    </v-card>

    <v-card class="pa-4">
      <v-card-title>Google Drive Import</v-card-title>
      <v-card-text>
        <v-alert type="info" density="compact">
          Setiap pengguna menghubungkan Google Drive sendiri di halaman <strong>Import Foto</strong>,
          lalu menjelajahi folder atau menempel link folder.
          Kredensial OAuth dikonfigurasi admin di <code>config/wargakita.env</code>.
        </v-alert>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/api'

const auth = useAuthStore()
const isAdminConfig = computed(() => auth.isAdminConfig)
const msg = ref('')
const msgType = ref('success')
const gmapsApiKey = ref('')
const savingGmaps = ref(false)

onMounted(async () => {
  if (isAdminConfig.value) {
    try {
      const { data } = await api.get('/settings/maps')
      gmapsApiKey.value = data.api_key || ''
    } catch {
      gmapsApiKey.value = ''
    }
  }
})

async function saveGmaps() {
  savingGmaps.value = true
  msg.value = ''
  try {
    const { data } = await api.put('/settings/maps', { api_key: gmapsApiKey.value.trim() })
    gmapsApiKey.value = data.api_key || ''
    msg.value = data.google_maps_enabled
      ? 'Google Maps API key berhasil disimpan'
      : 'Google Maps dinonaktifkan'
    msgType.value = 'success'
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menyimpan API key'
    msgType.value = 'error'
  } finally {
    savingGmaps.value = false
  }
}
</script>
