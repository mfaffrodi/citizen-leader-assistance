<template>
  <v-container class="fill-height" fluid>
    <v-row align="center" justify="center">
      <v-col cols="12" sm="8" md="4">
        <v-card class="elevation-4 pa-4">
          <div class="text-center mb-2">
            <AppLogo variant="horizontal" :size="72" class="mx-auto mb-3" />
            <v-card-title class="text-h5 text-center pa-0 mb-1">WargaKita</v-card-title>
            <v-card-subtitle class="text-center mb-4">Login Pimpinan Warga</v-card-subtitle>
          </div>
          <v-alert v-if="error" type="error" class="mb-4">{{ error }}</v-alert>
          <v-form autocomplete="on" @submit.prevent="submit">
            <v-text-field
              v-model="username"
              label="Username / Email"
              name="username"
              :autocomplete="AC.username"
              prepend-inner-icon="mdi-account"
              required
            />
            <v-text-field
              v-model="password"
              label="Password"
              name="password"
              :type="showPassword ? 'text' : 'password'"
              :autocomplete="AC.currentPassword"
              prepend-inner-icon="mdi-lock"
              :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
              required
              @click:append-inner="showPassword = !showPassword"
            />
            <v-btn type="submit" color="primary" block :loading="loading" class="mt-2">Masuk</v-btn>
          </v-form>
        </v-card>
      </v-col>
    </v-row>
  </v-container>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import api from '@/api'
import { AC } from '@/constants/autocomplete'
import AppLogo from '@/components/AppLogo.vue'

const username = ref('')
const password = ref('')
const showPassword = ref(false)
const error = ref('')
const loading = ref(false)
const auth = useAuthStore()
const router = useRouter()

onMounted(async () => {
  const { data } = await api.get('/setup/status')
  if (!data.is_setup_complete) router.push('/setup')
})

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    router.push('/dashboard')
  } catch (e) {
    error.value = e.response?.data?.detail || 'Login gagal'
  } finally {
    loading.value = false
  }
}
</script>
