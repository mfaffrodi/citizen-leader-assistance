<template>
  <v-container>
    <v-row class="mb-4">
      <v-col><h2>Data Kartu Keluarga</h2></v-col>
      <v-col class="text-right">
        <v-btn color="primary" to="/kk/new" prepend-icon="mdi-plus">Tambah KK</v-btn>
      </v-col>
    </v-row>
    <v-data-table :headers="headers" :items="items" :loading="loading" item-value="id">
      <template #item.actions="{ item }">
        <v-btn size="small" :to="`/kk/${item.id}`" icon="mdi-pencil" variant="text" />
      </template>
      <template #item.warga="{ item }">{{ item.warga?.length || 0 }} orang</template>
      <template #item.coords="{ item }">
        <span v-if="item.latitude">{{ item.latitude.toFixed(5) }}, {{ item.longitude.toFixed(5) }}</span>
        <span v-else class="text-grey">-</span>
      </template>
    </v-data-table>
  </v-container>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api'

const loading = ref(true)
const items = ref([])
const headers = [
  { title: 'No. KK', key: 'no_kk' },
  { title: 'Alamat', key: 'alamat' },
  { title: 'Anggota', key: 'warga' },
  { title: 'Koordinat', key: 'coords' },
  { title: 'Aksi', key: 'actions', sortable: false },
]

onMounted(async () => {
  const { data } = await api.get('/kk')
  items.value = data
  loading.value = false
})
</script>
