<template>
  <v-container>
    <h2 class="mb-4">Data Wilayah</h2>
    <v-alert type="info" density="compact" class="mb-4">
      Pilih kelurahan dari master data Indonesia (Provinsi → Kab/Kota → Kecamatan → Kelurahan), lalu kelola RW dan RT.
      Nomor RW/RT dapat dipilih dari daftar atau ditambahkan langsung.
    </v-alert>

    <v-row>
      <v-col cols="12" md="4">
        <v-card class="pa-4 mb-4">
          <v-card-title class="text-subtitle-1">Kelurahan</v-card-title>
          <v-list density="compact">
            <v-list-item
              v-for="k in kelurahan"
              :key="k.id"
              :title="k.name"
              :subtitle="kelurahanSubtitle(k)"
              :active="selectedKelurahan === k.id"
              @click="selectKelurahan(k.id)"
            />
          </v-list>
          <v-btn
            v-if="canManageKelurahan"
            variant="outlined"
            size="small"
            prepend-icon="mdi-plus"
            class="mt-2"
            @click="openKelurahanDialog"
          >
            Tambah Kelurahan
          </v-btn>
        </v-card>
      </v-col>

      <v-col cols="12" md="4">
        <v-card class="pa-4 mb-4">
          <v-card-title class="text-subtitle-1">RW</v-card-title>
          <v-list density="compact">
            <v-list-item
              v-for="r in rwList"
              :key="r.id"
              :title="`RW ${r.number}`"
              :active="selectedRw === r.id"
              @click="selectRw(r.id)"
            />
          </v-list>
          <v-combobox
            v-if="canManageRw && selectedKelurahan"
            v-model="rwAddSelection"
            :items="rwList"
            item-title="label"
            item-value="id"
            label="Tambah / pilih RW"
            :autocomplete="AC.wilayah.rw"
            density="compact"
            class="mt-2"
            hint="Ketik nomor RW baru atau pilih dari daftar"
            persistent-hint
            :loading="savingRw"
            @update:model-value="onAddRw"
          />
          <v-alert v-else-if="!selectedKelurahan" type="info" density="compact" class="mt-2">
            Pilih kelurahan dulu.
          </v-alert>
        </v-card>
      </v-col>

      <v-col cols="12" md="4">
        <v-card class="pa-4 mb-4">
          <v-card-title class="text-subtitle-1">RT</v-card-title>
          <v-list density="compact">
            <v-list-item
              v-for="r in rtList"
              :key="r.id"
              :title="`RT ${r.number}`"
            />
          </v-list>
          <v-combobox
            v-if="canManageRt && selectedRw"
            v-model="rtAddSelection"
            :items="rtList"
            item-title="label"
            item-value="id"
            label="Tambah / pilih RT"
            :autocomplete="AC.wilayah.rt"
            density="compact"
            class="mt-2"
            hint="Ketik nomor RT baru atau pilih dari daftar"
            persistent-hint
            :loading="savingRt"
            @update:model-value="onAddRt"
          />
          <v-alert v-else-if="!selectedRw" type="info" density="compact" class="mt-2">
            Pilih RW dulu.
          </v-alert>
        </v-card>
      </v-col>
    </v-row>

    <v-alert v-if="msg" :type="msgType" class="mt-2">{{ msg }}</v-alert>

    <v-dialog v-model="showKelurahanDialog" max-width="640">
      <v-card class="pa-4">
        <v-card-title>Tambah Kelurahan dari Master</v-card-title>
        <v-card-text>
          <fieldset class="border-0 pa-0 ma-0" autocomplete="off">
          <v-row dense>
            <v-col cols="12" sm="6">
              <v-select
                v-model="masterProvinsiId"
                :items="provinsiList"
                item-title="name"
                item-value="id"
                label="Provinsi"
                name="wk-provinsi"
                :autocomplete="AC.wilayah.provinsi"
                density="compact"
                :loading="loadingProvinsi"
                @update:model-value="onMasterProvinsiChange"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-select
                v-model="masterKabupatenId"
                :items="kabupatenList"
                item-title="name"
                item-value="id"
                label="Kabupaten / Kota"
                name="wk-kabupaten"
                :autocomplete="AC.wilayah.kabupaten"
                density="compact"
                :disabled="!masterProvinsiId"
                :loading="loadingKabupaten"
                @update:model-value="onMasterKabupatenChange"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-select
                v-model="masterKecamatanId"
                :items="kecamatanList"
                item-title="name"
                item-value="id"
                label="Kecamatan"
                name="wk-kecamatan"
                :autocomplete="AC.wilayah.kecamatan"
                density="compact"
                :disabled="!masterKabupatenId"
                :loading="loadingKecamatan"
                @update:model-value="onMasterKecamatanChange"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-autocomplete
                v-model="masterKelurahanId"
                :items="kelurahanMasterList"
                item-title="name"
                item-value="id"
                label="Kelurahan / Desa"
                name="wk-kelurahan"
                :autocomplete="AC.wilayah.kelurahan"
                density="compact"
                :disabled="!masterKecamatanId"
                :loading="loadingKelurahan"
              />
            </v-col>
          </v-row>
          </fieldset>
        </v-card-text>
        <v-card-actions>
          <v-btn @click="showKelurahanDialog = false">Batal</v-btn>
          <v-btn color="primary" :loading="saving" :disabled="!masterKelurahanId" @click="createKelurahanFromMaster">
            Simpan
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/api'
import { AC } from '@/constants/autocomplete'

const auth = useAuthStore()
const kelurahan = ref([])
const rwList = ref([])
const rtList = ref([])
const selectedKelurahan = ref(null)
const selectedRw = ref(null)
const showKelurahanDialog = ref(false)
const saving = ref(false)
const savingRw = ref(false)
const savingRt = ref(false)
const msg = ref('')
const msgType = ref('success')
const rwAddSelection = ref(null)
const rtAddSelection = ref(null)

const masterProvinsiId = ref(null)
const masterKabupatenId = ref(null)
const masterKecamatanId = ref(null)
const masterKelurahanId = ref(null)
const provinsiList = ref([])
const kabupatenList = ref([])
const kecamatanList = ref([])
const kelurahanMasterList = ref([])
const loadingProvinsi = ref(false)
const loadingKabupaten = ref(false)
const loadingKecamatan = ref(false)
const loadingKelurahan = ref(false)

const role = computed(() => auth.user?.role || '')
const canManageKelurahan = computed(() => ['super_admin', 'camat'].includes(role.value))
const canManageRw = computed(() => ['super_admin', 'camat', 'lurah'].includes(role.value))
const canManageRt = computed(() => ['super_admin', 'camat', 'lurah', 'rw'].includes(role.value))

function kelurahanSubtitle(k) {
  const parts = [k.kecamatan_name, k.kabupaten_name, k.provinsi_name].filter(Boolean)
  return parts.length ? parts.join(', ') : k.code || '-'
}

function parseNumber(value) {
  if (value == null || value === '') return null
  if (typeof value === 'object') return value.number ?? null
  const n = parseInt(String(value).replace(/\D/g, ''), 10)
  return Number.isFinite(n) && n > 0 ? n : null
}

async function loadKelurahan() {
  const { data } = await api.get('/kelurahan')
  kelurahan.value = data
  if (!selectedKelurahan.value && data.length) {
    selectedKelurahan.value = data[0].id
    await loadRw()
  }
}

async function loadRw() {
  if (!selectedKelurahan.value) {
    rwList.value = []
    return
  }
  const { data } = await api.get('/rw', { params: { kelurahan_id: selectedKelurahan.value } })
  rwList.value = data.map((r) => ({ ...r, label: r.label || `RW ${r.number}` }))
  selectedRw.value = data[0]?.id || null
  await loadRt()
}

async function loadRt() {
  if (!selectedRw.value) {
    rtList.value = []
    return
  }
  const { data } = await api.get('/rt', { params: { rw_id: selectedRw.value } })
  rtList.value = data.map((r) => ({ ...r, label: r.label || `RT ${r.number}` }))
}

function selectKelurahan(id) {
  selectedKelurahan.value = id
  rwAddSelection.value = null
  rtAddSelection.value = null
  loadRw()
}

function selectRw(id) {
  selectedRw.value = id
  rtAddSelection.value = null
  loadRt()
}

function openKelurahanDialog() {
  masterProvinsiId.value = null
  masterKabupatenId.value = null
  masterKecamatanId.value = null
  masterKelurahanId.value = null
  kabupatenList.value = []
  kecamatanList.value = []
  kelurahanMasterList.value = []
  showKelurahanDialog.value = true
  if (!provinsiList.value.length) loadProvinsi()
}

async function loadProvinsi() {
  loadingProvinsi.value = true
  try {
    const { data } = await api.get('/wilayah/provinsi')
    provinsiList.value = data
  } finally {
    loadingProvinsi.value = false
  }
}

async function onMasterProvinsiChange() {
  masterKabupatenId.value = null
  masterKecamatanId.value = null
  masterKelurahanId.value = null
  kabupatenList.value = []
  kecamatanList.value = []
  kelurahanMasterList.value = []
  if (!masterProvinsiId.value) return
  loadingKabupaten.value = true
  try {
    const { data } = await api.get('/wilayah/kabupaten', { params: { provinsi_id: masterProvinsiId.value } })
    kabupatenList.value = data
  } finally {
    loadingKabupaten.value = false
  }
}

async function onMasterKabupatenChange() {
  masterKecamatanId.value = null
  masterKelurahanId.value = null
  kecamatanList.value = []
  kelurahanMasterList.value = []
  if (!masterKabupatenId.value) return
  loadingKecamatan.value = true
  try {
    const { data } = await api.get('/wilayah/kecamatan', { params: { kabupaten_id: masterKabupatenId.value } })
    kecamatanList.value = data
  } finally {
    loadingKecamatan.value = false
  }
}

async function onMasterKecamatanChange() {
  masterKelurahanId.value = null
  kelurahanMasterList.value = []
  if (!masterKecamatanId.value) return
  loadingKelurahan.value = true
  try {
    const { data } = await api.get('/wilayah/kelurahan', { params: { kecamatan_id: masterKecamatanId.value } })
    kelurahanMasterList.value = data
  } finally {
    loadingKelurahan.value = false
  }
}

async function createKelurahanFromMaster() {
  saving.value = true
  msg.value = ''
  try {
    await api.post('/kelurahan/from-master', { wilayah_kelurahan_id: masterKelurahanId.value })
    showKelurahanDialog.value = false
    msg.value = 'Kelurahan berhasil ditambahkan'
    msgType.value = 'success'
    await loadKelurahan()
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menambah kelurahan'
    msgType.value = 'error'
  } finally {
    saving.value = false
  }
}

async function onAddRw(value) {
  if (!value || !selectedKelurahan.value) return
  if (typeof value === 'object' && value.id) {
    selectedRw.value = value.id
    await loadRt()
    rwAddSelection.value = null
    return
  }
  const num = parseNumber(value)
  if (!num) return
  savingRw.value = true
  msg.value = ''
  try {
    await api.post('/rw', { kelurahan_id: selectedKelurahan.value, number: num })
    msg.value = `RW ${num} berhasil ditambahkan`
    msgType.value = 'success'
    rwAddSelection.value = null
    await loadRw()
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menambah RW'
    msgType.value = 'error'
  } finally {
    savingRw.value = false
  }
}

async function onAddRt(value) {
  if (!value || !selectedRw.value) return
  if (typeof value === 'object' && value.id) {
    rtAddSelection.value = null
    return
  }
  const num = parseNumber(value)
  if (!num) return
  savingRt.value = true
  msg.value = ''
  try {
    await api.post('/rt', { rw_id: selectedRw.value, number: num })
    msg.value = `RT ${num} berhasil ditambahkan`
    msgType.value = 'success'
    rtAddSelection.value = null
    await loadRt()
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menambah RT'
    msgType.value = 'error'
  } finally {
    savingRt.value = false
  }
}

onMounted(loadKelurahan)
</script>
