<template>
  <v-container>
    <v-row class="mb-4">
      <v-col><h2>Pengguna & Scope Wilayah</h2></v-col>
      <v-col class="text-right"><v-btn color="primary" @click="openCreate">Tambah User</v-btn></v-col>
    </v-row>

    <v-alert type="info" density="compact" class="mb-4">
      Scope wilayah menentukan data KK yang dapat dilihat user: Camat (tenant), Lurah (kelurahan), RW, RT.
    </v-alert>

    <v-data-table :headers="headers" :items="users" :loading="loading">
      <template #item.role="{ item }"><v-chip size="small">{{ item.role }}</v-chip></template>
      <template #item.scope="{ item }">{{ scopeLabel(item) }}</template>
      <template #item.actions="{ item }">
        <v-btn size="small" variant="text" @click="openEdit(item)">Atur Scope</v-btn>
      </template>
    </v-data-table>

    <v-dialog v-model="dialog" max-width="560" persistent>
      <v-card class="pa-4">
        <v-card-title>{{ editingId ? 'Atur Scope Pengguna' : 'Tambah Pengguna' }}</v-card-title>
        <v-form autocomplete="off" @submit.prevent="save">
          <template v-if="!editingId">
            <input type="text" tabindex="-1" aria-hidden="true" class="wk-autofill-trap" autocomplete="username" />
            <input type="password" tabindex="-1" aria-hidden="true" class="wk-autofill-trap" autocomplete="current-password" />
          </template>
          <v-text-field
            v-model="form.email"
            label="Email"
            type="email"
            :disabled="!!editingId"
            name="wk-user-email"
            :autocomplete="AC.userEmail"
          />
          <v-text-field
            v-model="form.full_name"
            label="Nama Lengkap"
            name="wk-user-fullname"
            :autocomplete="AC.userName"
          />
          <v-select v-model="form.role" :items="roles" label="Role" autocomplete="off" @update:model-value="onRoleChange" />
          <v-select
            v-if="showKelurahan"
            v-model="form.kelurahan_id"
            :items="kelurahan"
            item-title="name"
            item-value="id"
            label="Kelurahan (scope)"
            clearable
            autocomplete="off"
            @update:model-value="loadRw"
          />
          <v-combobox
            v-if="showRw"
            v-model="rwSelection"
            :items="rwList"
            item-title="label"
            item-value="id"
            label="RW (scope)"
            clearable
            :autocomplete="AC.wilayah.rw"
            hint="Pilih atau ketik nomor RW baru"
            persistent-hint
            @update:model-value="onRwScopeChange"
          />
          <v-combobox
            v-if="showRt"
            v-model="rtSelection"
            :items="rtList"
            item-title="label"
            item-value="id"
            label="RT (scope)"
            clearable
            :autocomplete="AC.wilayah.rt"
            hint="Pilih atau ketik nomor RT baru"
            persistent-hint
            @update:model-value="onRtScopeChange"
          />
          <v-text-field
            v-if="!editingId"
            v-model="form.password"
            label="Password awal"
            type="password"
            name="wk-user-new-password"
            :autocomplete="AC.newPassword"
          />
          <v-btn type="submit" color="primary" class="mt-2" :loading="saving">Simpan</v-btn>
          <v-btn variant="text" class="mt-2 ml-2" type="button" @click="dialog = false">Batal</v-btn>
        </v-form>
      </v-card>
    </v-dialog>

    <v-alert v-if="msg" :type="msgType" class="mt-4">{{ msg }}</v-alert>
  </v-container>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import api from '@/api'
import { AC } from '@/constants/autocomplete'

const users = ref([])
const kelurahan = ref([])
const rwList = ref([])
const rtList = ref([])
const rwSelection = ref(null)
const rtSelection = ref(null)
const loading = ref(true)
const dialog = ref(false)
const saving = ref(false)
const editingId = ref(null)
const msg = ref('')
const msgType = ref('success')
const roles = ['camat', 'lurah', 'rw', 'rt']
const form = ref(emptyForm())
const headers = [
  { title: 'Email', key: 'email' },
  { title: 'Nama', key: 'full_name' },
  { title: 'Role', key: 'role' },
  { title: 'Scope', key: 'scope' },
  { title: '', key: 'actions', sortable: false },
]

const showKelurahan = computed(() => ['lurah', 'rw', 'rt'].includes(form.value.role))
const showRw = computed(() => ['rw', 'rt'].includes(form.value.role))
const showRt = computed(() => form.value.role === 'rt')

function emptyForm() {
  return { email: '', full_name: '', role: 'rt', password: '', kelurahan_id: null, rw_id: null, rt_id: null }
}

function scopeLabel(user) {
  if (user.rt_id) return `RT (assigned)`
  if (user.rw_id) return `RW (assigned)`
  if (user.kelurahan_id) return `Kelurahan (assigned)`
  if (user.role === 'camat') return 'Seluruh tenant'
  return '-'
}

function parseNumber(value) {
  if (value == null || value === '') return null
  if (typeof value === 'object') return value.number ?? null
  const n = parseInt(String(value).replace(/\D/g, ''), 10)
  return Number.isFinite(n) && n > 0 ? n : null
}

function onRoleChange() {
  form.value.kelurahan_id = null
  form.value.rw_id = null
  form.value.rt_id = null
  rwSelection.value = null
  rtSelection.value = null
}

async function loadRw() {
  if (!form.value.kelurahan_id) {
    rwList.value = []
    return
  }
  const { data } = await api.get('/rw', { params: { kelurahan_id: form.value.kelurahan_id } })
  rwList.value = data.map((r) => ({ ...r, label: r.label || `RW ${r.number}` }))
}

async function loadRt() {
  if (!form.value.rw_id) {
    rtList.value = []
    return
  }
  const { data } = await api.get('/rt', { params: { rw_id: form.value.rw_id } })
  rtList.value = data.map((r) => ({ ...r, label: r.label || `RT ${r.number}` }))
}

async function onRwScopeChange(value) {
  form.value.rt_id = null
  rtSelection.value = null
  if (!value || !form.value.kelurahan_id) {
    form.value.rw_id = null
    rtList.value = []
    return
  }
  if (typeof value === 'object' && value.id) {
    form.value.rw_id = value.id
    await loadRt()
    return
  }
  const num = parseNumber(value)
  if (!num) return
  try {
    const { data } = await api.post('/rw', { kelurahan_id: form.value.kelurahan_id, number: num })
    rwSelection.value = { ...data, label: data.label || `RW ${data.number}` }
    form.value.rw_id = data.id
    await loadRw()
    await loadRt()
  } catch {
    /* ignore */
  }
}

async function onRtScopeChange(value) {
  if (!value || !form.value.rw_id) {
    form.value.rt_id = null
    return
  }
  if (typeof value === 'object' && value.id) {
    form.value.rt_id = value.id
    return
  }
  const num = parseNumber(value)
  if (!num) return
  try {
    const { data } = await api.post('/rt', { rw_id: form.value.rw_id, number: num })
    rtSelection.value = { ...data, label: data.label || `RT ${data.number}` }
    form.value.rt_id = data.id
    await loadRt()
  } catch {
    /* ignore */
  }
}

async function load() {
  loading.value = true
  const [usersRes, kelRes] = await Promise.all([api.get('/users'), api.get('/kelurahan')])
  users.value = usersRes.data
  kelurahan.value = kelRes.data
  loading.value = false
}

function openCreate() {
  editingId.value = null
  form.value = emptyForm()
  dialog.value = true
}

async function openEdit(user) {
  editingId.value = user.id
  form.value = {
    email: user.email,
    full_name: user.full_name,
    role: user.role,
    password: '',
    kelurahan_id: user.kelurahan_id,
    rw_id: user.rw_id,
    rt_id: user.rt_id,
  }
  if (user.kelurahan_id) await loadRw()
  if (user.rw_id) {
    rwSelection.value = rwList.value.find((r) => r.id === user.rw_id) || null
    await loadRt()
  }
  if (user.rt_id) {
    rtSelection.value = rtList.value.find((r) => r.id === user.rt_id) || null
  }
  dialog.value = true
}

async function save() {
  saving.value = true
  msg.value = ''
  try {
    if (editingId.value) {
      await api.patch(`/users/${editingId.value}`, {
        full_name: form.value.full_name,
        role: form.value.role,
        kelurahan_id: form.value.kelurahan_id,
        rw_id: form.value.rw_id,
        rt_id: form.value.rt_id,
      })
    } else {
      await api.post('/users', form.value)
    }
    dialog.value = false
    msg.value = 'Data pengguna disimpan'
    msgType.value = 'success'
    await load()
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menyimpan'
    msgType.value = 'error'
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.wk-autofill-trap {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
  pointer-events: none;
  overflow: hidden;
}
</style>
