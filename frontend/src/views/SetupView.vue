<template>
  <v-container>
    <v-row justify="center">
      <v-col cols="12" md="8">
        <v-card class="pa-4">
          <v-card-title class="d-flex align-center ga-3">
            <AppLogo :size="40" />
            <span>Setup Awal WargaKita</span>
          </v-card-title>
          <v-card-text>
            <v-alert type="info" class="mb-4">
              Masukkan password admin dari file <code>config/admin.yaml</code>, lalu lengkapi konfigurasi awal.
              Kredensial Google OAuth dikonfigurasi di <code>config/wargakita.env</code> pada server.
            </v-alert>
            <v-form autocomplete="off" @submit.prevent="submit">
              <v-text-field
                v-model="form.admin_password"
                label="Password Admin (dari config)"
                type="password"
                name="wk-setup-admin-password"
                :autocomplete="AC.currentPassword"
                required
              />
              <v-text-field
                v-model="form.new_password"
                label="Password Baru"
                type="password"
                name="wk-setup-new-password"
                :autocomplete="AC.newPassword"
                required
              />
              <v-text-field v-model="form.tenant_name" label="Nama Tenant (Kecamatan/Kelurahan)" autocomplete="off" required />
              <v-text-field v-model="form.tenant_slug" label="Slug Tenant" autocomplete="off" required />
              <v-divider class="my-4" />
              <v-text-field
                v-model="form.admin_email"
                label="Email Admin"
                type="email"
                name="wk-setup-admin-email"
                autocomplete="off"
                required
              />
              <v-text-field v-model="form.admin_name" label="Nama Admin" autocomplete="off" required />
              <v-btn type="submit" color="primary" :loading="loading" class="mt-4">Simpan & Selesai Setup</v-btn>
            </v-form>
            <v-alert v-if="error" type="error" class="mt-4">{{ error }}</v-alert>
            <v-alert v-if="success" type="success" class="mt-4">Setup berhasil! <router-link to="/login">Login sekarang</router-link></v-alert>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup>
import { ref } from 'vue'
import api from '@/api'
import { AC } from '@/constants/autocomplete'
import AppLogo from '@/components/AppLogo.vue'

const loading = ref(false)
const error = ref('')
const success = ref(false)
const form = ref({
  admin_password: '',
  new_password: '',
  tenant_name: '',
  tenant_slug: '',
  admin_email: '',
  admin_name: '',
})

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await api.post('/setup', form.value)
    success.value = true
  } catch (e) {
    error.value = e.response?.data?.detail || 'Setup gagal'
  } finally {
    loading.value = false
  }
}
</script>
