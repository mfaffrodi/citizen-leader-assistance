<template>
  <v-container>
    <v-row class="mb-4">
      <v-col><h2>Kelola Pengguna</h2></v-col>
      <v-col class="text-right"><v-btn color="primary" @click="dialog = true">Tambah User</v-btn></v-col>
    </v-row>
    <v-data-table :headers="headers" :items="users" :loading="loading">
      <template #item.role="{ item }"><v-chip size="small">{{ item.role }}</v-chip></template>
    </v-data-table>

    <v-dialog v-model="dialog" max-width="500">
      <v-card class="pa-4">
        <v-card-title>Tambah Pengguna</v-card-title>
        <v-text-field v-model="form.email" label="Email" type="email" />
        <v-text-field v-model="form.full_name" label="Nama Lengkap" />
        <v-select v-model="form.role" :items="roles" label="Role" />
        <v-text-field v-model="form.password" label="Password (opsional)" type="password" />
        <v-btn color="primary" class="mt-2" @click="createUser">Simpan</v-btn>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '@/api'

const users = ref([])
const loading = ref(true)
const dialog = ref(false)
const roles = ['camat', 'lurah', 'rw', 'rt']
const form = ref({ email: '', full_name: '', role: 'rt', password: '' })
const headers = [
  { title: 'Email', key: 'email' },
  { title: 'Nama', key: 'full_name' },
  { title: 'Role', key: 'role' },
]

async function load() {
  const { data } = await api.get('/users')
  users.value = data
  loading.value = false
}

async function createUser() {
  await api.post('/users', form.value)
  dialog.value = false
  form.value = { email: '', full_name: '', role: 'rt', password: '' }
  await load()
}

onMounted(load)
</script>
