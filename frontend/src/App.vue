<template>
  <v-app>
    <ThemeToggle v-if="!auth.isLoggedIn" fixed btn-color="primary" />

    <v-navigation-drawer
      v-if="auth.isLoggedIn"
      v-model="drawer"
      app
      color="sidebar"
      theme="dark"
      class="app-drawer"
    >
      <v-list-item class="py-3 drawer-brand">
        <template #prepend>
          <AppLogo :size="36" class="mr-1" />
        </template>
        <v-list-item-title>WargaKita</v-list-item-title>
        <v-list-item-subtitle>Kelola Data Warga</v-list-item-subtitle>
      </v-list-item>
      <v-divider class="border-opacity-25" />

      <v-list-subheader class="text-accent">Operasional</v-list-subheader>
      <v-list nav density="comfortable" color="accent" base-color="grey-lighten-3" class="drawer-menu px-2">
        <v-list-item
          v-for="item in userMenu"
          :key="item.to"
          :to="item.to"
          :prepend-icon="item.icon"
          :title="item.title"
          rounded="lg"
          class="mb-1"
        />
      </v-list>

      <template v-if="showAdminMenu">
        <v-divider class="border-opacity-25 my-2" />
        <v-list-subheader class="text-accent">Administrasi</v-list-subheader>
        <v-list nav density="comfortable" color="accent" base-color="grey-lighten-3" class="drawer-menu px-2">
          <v-list-item
            v-for="item in adminMenuVisible"
            :key="item.to"
            :to="item.to"
            :prepend-icon="item.icon"
            :title="item.title"
            rounded="lg"
            class="mb-1"
          />
        </v-list>
      </template>

      <template #append>
        <div class="pa-4">
          <v-btn block variant="outlined" color="accent" @click="logout">Keluar</v-btn>
        </div>
      </template>
    </v-navigation-drawer>

    <v-app-bar v-if="auth.isLoggedIn" color="primary" theme="dark" app elevation="2" density="compact">
      <v-app-bar-nav-icon @click="drawer = !drawer" />
      <v-toolbar-title class="app-bar-title">WargaKita</v-toolbar-title>
      <v-spacer />
      <span class="text-caption mr-2 d-none d-sm-inline">{{ auth.user?.full_name }} ({{ auth.user?.role }})</span>
      <ThemeToggle btn-color="accent" variant="text" />
    </v-app-bar>

    <v-main>
      <router-view />
    </v-main>

    <PwaPrompt />
  </v-app>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import ThemeToggle from '@/components/ThemeToggle.vue'
import PwaPrompt from '@/components/PwaPrompt.vue'
import AppLogo from '@/components/AppLogo.vue'

const auth = useAuthStore()
const router = useRouter()
const drawer = ref(true)

const userMenu = [
  { to: '/dashboard', icon: 'mdi-view-dashboard', title: 'Dashboard' },
  { to: '/kk', icon: 'mdi-card-account-details', title: 'Data KK' },
  { to: '/import', icon: 'mdi-camera', title: 'Import Foto' },
  { to: '/map', icon: 'mdi-map', title: 'Peta Lokasi' },
]

const adminMenu = [
  { to: '/admin/wilayah', icon: 'mdi-map-marker-multiple', title: 'Data Wilayah', roles: ['super_admin', 'camat', 'lurah', 'rw'] },
  { to: '/admin/users', icon: 'mdi-account-group', title: 'Pengguna & Scope', roles: ['super_admin', 'camat', 'lurah'] },
  { to: '/admin/ocr-calibration', icon: 'mdi-grid', title: 'Kalibrasi OCR', roles: ['super_admin', 'camat'] },
  { to: '/admin/settings', icon: 'mdi-cog', title: 'Pengaturan Sistem', roles: ['super_admin', 'camat'] },
]

const showAdminMenu = computed(() => ['super_admin', 'camat', 'lurah', 'rw'].includes(auth.user?.role))

const adminMenuVisible = computed(() =>
  adminMenu.filter((item) => item.roles.includes(auth.user?.role)),
)

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.app-drawer :deep(.drawer-brand .v-list-item-title) {
  font-weight: 700;
  font-size: 1.1rem;
}

.app-drawer :deep(.drawer-menu .v-list-item--active) {
  background: rgba(255, 179, 0, 0.18);
}

.app-drawer :deep(.drawer-menu .v-list-item--active .v-list-item-title),
.app-drawer :deep(.drawer-menu .v-list-item--active .v-icon) {
  color: #FFB300 !important;
  font-weight: 600;
}

.app-bar-title {
  font-size: 1rem;
  font-weight: 600;
}
</style>
