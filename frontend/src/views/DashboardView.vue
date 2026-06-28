<template>
  <v-container>
    <v-row>
      <v-col v-for="stat in cards" :key="stat.title" cols="12" sm="6" md="3">
        <v-card :color="stat.color" dark>
          <v-card-text>
            <div class="text-h4">{{ stat.value }}</div>
            <div>{{ stat.title }}</div>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
    <v-row class="mt-4">
      <v-col cols="12">
        <v-card>
          <v-card-title>Selamat Datang, {{ auth.user?.full_name }}</v-card-title>
          <v-card-text>
            <p>Kelola data Kartu Keluarga (KK) dan warga di wilayah Anda.</p>
            <v-btn color="primary" to="/kk/new" class="mr-2">Tambah KK</v-btn>
            <v-btn color="secondary" to="/import">Import Foto KK</v-btn>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/api'

const auth = useAuthStore()
const stats = ref({ total_kk: 0, total_warga: 0, total_rt: 0, pending_ocr: 0 })

const cards = computed(() => [
  { title: 'Total KK', value: stats.value.total_kk, color: 'primary' },
  { title: 'Total Warga', value: stats.value.total_warga, color: 'success' },
  { title: 'Total RT', value: stats.value.total_rt, color: 'info' },
  { title: 'OCR Pending', value: stats.value.pending_ocr, color: 'warning' },
])

onMounted(async () => {
  const { data } = await api.get('/dashboard/stats')
  stats.value = data
})
</script>
