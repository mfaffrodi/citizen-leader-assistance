<template>
  <fieldset class="wilayah-rw-rt-picker border-0 pa-0 ma-0" autocomplete="off">
    <v-alert v-if="kelurahanError" type="error" density="compact" class="mb-2">{{ kelurahanError }}</v-alert>
    <v-row dense>
      <v-col cols="12" sm="6">
        <v-select
          v-model="provinsiId"
          :items="provinsiList"
          item-title="name"
          item-value="id"
          label="Provinsi"
          name="wk-provinsi"
          :autocomplete="AC.wilayah.provinsi"
          density="compact"
          clearable
          :loading="loadingProvinsi"
          @update:model-value="onProvinsiChange"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-select
          v-model="kabupatenId"
          :items="kabupatenList"
          item-title="name"
          item-value="id"
          label="Kabupaten / Kota"
          name="wk-kabupaten"
          :autocomplete="AC.wilayah.kabupaten"
          density="compact"
          clearable
          :disabled="!provinsiId"
          :loading="loadingKabupaten"
          @update:model-value="onKabupatenChange"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-select
          v-model="kecamatanId"
          :items="kecamatanList"
          item-title="name"
          item-value="id"
          label="Kecamatan"
          name="wk-kecamatan"
          :autocomplete="AC.wilayah.kecamatan"
          density="compact"
          clearable
          :disabled="!kabupatenId"
          :loading="loadingKecamatan"
          @update:model-value="onKecamatanChange"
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
          clearable
          :disabled="!kecamatanId"
          :loading="loadingKelurahan"
          @update:model-value="onMasterKelurahanChange"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-combobox
          v-model="rwSelection"
          :items="rwItems"
          item-title="label"
          return-object
          label="RW"
          name="wk-rw"
          :autocomplete="AC.wilayah.rw"
          density="compact"
          :disabled="!tenantKelurahanId"
          :loading="loadingRw || savingRw"
          hint="Pilih dari daftar atau ketik nomor RW"
          persistent-hint
          @update:model-value="onRwInput"
          @keydown.enter.prevent="commitRwInput"
          @blur="commitRwInput"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-combobox
          v-model="rtSelection"
          :items="rtItems"
          item-title="label"
          return-object
          label="RT"
          name="wk-rt"
          :autocomplete="AC.wilayah.rt"
          density="compact"
          :disabled="!selectedRwId"
          :loading="loadingRt || savingRt"
          hint="Pilih dari daftar atau ketik nomor RT"
          persistent-hint
          @update:model-value="onRtInput"
          @keydown.enter.prevent="commitRtInput"
          @blur="commitRtInput"
        />
      </v-col>
    </v-row>
  </fieldset>
</template>

<script setup>
import { ref, watch } from 'vue'
import api from '@/api'
import { AC } from '@/constants/autocomplete'
import { extractUuid, parseRwRtNumber } from '@/utils/uuid'

const props = defineProps({
  modelValue: { type: [String, null], default: null },
})

const emit = defineEmits(['update:modelValue'])

const provinsiId = ref(null)
const kabupatenId = ref(null)
const kecamatanId = ref(null)
const masterKelurahanId = ref(null)
const tenantKelurahanId = ref(null)
const selectedRwId = ref(null)
const kelurahanError = ref('')

const provinsiList = ref([])
const kabupatenList = ref([])
const kecamatanList = ref([])
const kelurahanMasterList = ref([])
const rwItems = ref([])
const rtItems = ref([])

const rwSelection = ref(null)
const rtSelection = ref(null)

const loadingProvinsi = ref(false)
const loadingKabupaten = ref(false)
const loadingKecamatan = ref(false)
const loadingKelurahan = ref(false)
const loadingRw = ref(false)
const loadingRt = ref(false)
const savingRw = ref(false)
const savingRt = ref(false)

function syncRtId(value) {
  const id = extractUuid(value)
  emit('update:modelValue', id)
  return id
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

async function onProvinsiChange() {
  kabupatenId.value = null
  kecamatanId.value = null
  masterKelurahanId.value = null
  tenantKelurahanId.value = null
  kelurahanError.value = ''
  resetRwRt()
  kabupatenList.value = []
  kecamatanList.value = []
  kelurahanMasterList.value = []
  if (!provinsiId.value) return
  loadingKabupaten.value = true
  try {
    const { data } = await api.get('/wilayah/kabupaten', { params: { provinsi_id: provinsiId.value } })
    kabupatenList.value = data
  } finally {
    loadingKabupaten.value = false
  }
}

async function onKabupatenChange() {
  kecamatanId.value = null
  masterKelurahanId.value = null
  tenantKelurahanId.value = null
  kelurahanError.value = ''
  resetRwRt()
  kecamatanList.value = []
  kelurahanMasterList.value = []
  if (!kabupatenId.value) return
  loadingKecamatan.value = true
  try {
    const { data } = await api.get('/wilayah/kecamatan', { params: { kabupaten_id: kabupatenId.value } })
    kecamatanList.value = data
  } finally {
    loadingKecamatan.value = false
  }
}

async function onKecamatanChange() {
  masterKelurahanId.value = null
  tenantKelurahanId.value = null
  kelurahanError.value = ''
  resetRwRt()
  kelurahanMasterList.value = []
  if (!kecamatanId.value) return
  loadingKelurahan.value = true
  try {
    const { data } = await api.get('/wilayah/kelurahan', { params: { kecamatan_id: kecamatanId.value } })
    kelurahanMasterList.value = data
  } finally {
    loadingKelurahan.value = false
  }
}

async function resolveTenantKelurahan(wilayahKelurahanId) {
  try {
    const { data } = await api.post('/kelurahan/from-master', { wilayah_kelurahan_id: wilayahKelurahanId })
    return data.id
  } catch {
    const { data: list } = await api.get('/kelurahan')
    const found = list.find((k) => k.wilayah_kelurahan_id === wilayahKelurahanId)
    return found?.id || null
  }
}

async function onMasterKelurahanChange() {
  tenantKelurahanId.value = null
  kelurahanError.value = ''
  resetRwRt()
  if (!masterKelurahanId.value) return
  const kelId = await resolveTenantKelurahan(masterKelurahanId.value)
  if (!kelId) {
    kelurahanError.value = 'Gagal mengaktifkan kelurahan. Pastikan Anda punya akses atau hubungi admin.'
    return
  }
  tenantKelurahanId.value = kelId
  await loadRwList()
}

async function loadRwList() {
  if (!tenantKelurahanId.value) {
    rwItems.value = []
    return
  }
  loadingRw.value = true
  try {
    const { data } = await api.get('/rw', { params: { kelurahan_id: tenantKelurahanId.value } })
    rwItems.value = data.map((r) => ({ ...r, label: r.label || `RW ${r.number}` }))
  } finally {
    loadingRw.value = false
  }
}

async function loadRtList() {
  if (!selectedRwId.value) {
    rtItems.value = []
    return
  }
  loadingRt.value = true
  try {
    const { data } = await api.get('/rt', { params: { rw_id: selectedRwId.value } })
    rtItems.value = data.map((r) => ({ ...r, label: r.label || `RT ${r.number}` }))
  } finally {
    loadingRt.value = false
  }
}

function resetRwRt() {
  selectedRwId.value = null
  rwSelection.value = null
  rtSelection.value = null
  rwItems.value = []
  rtItems.value = []
  emit('update:modelValue', null)
}

function onRwInput(value) {
  kelurahanError.value = ''
  rtSelection.value = null
  emit('update:modelValue', null)
  if (!value || !tenantKelurahanId.value) {
    selectedRwId.value = null
    rtItems.value = []
    return
  }
  const existingId = extractUuid(value)
  if (existingId) {
    selectedRwId.value = existingId
    loadRtList()
    return
  }
  selectedRwId.value = null
  rtItems.value = []
}

async function commitRwInput() {
  if (!tenantKelurahanId.value || rwSelection.value == null || rwSelection.value === '') return
  const existingId = extractUuid(rwSelection.value)
  if (existingId) {
    selectedRwId.value = existingId
    await loadRtList()
    return
  }
  const num = parseRwRtNumber(rwSelection.value)
  if (!num) return
  savingRw.value = true
  kelurahanError.value = ''
  try {
    const { data } = await api.post('/rw', { kelurahan_id: tenantKelurahanId.value, number: num })
    rwSelection.value = { ...data, label: data.label || `RW ${data.number}` }
    selectedRwId.value = data.id
    await loadRwList()
    await loadRtList()
  } catch {
    kelurahanError.value = 'Gagal menambah RW.'
  } finally {
    savingRw.value = false
  }
}

function onRtInput(value) {
  kelurahanError.value = ''
  if (!value || !selectedRwId.value) {
    emit('update:modelValue', null)
    return
  }
  syncRtId(value)
}

async function commitRtInput() {
  if (!selectedRwId.value || rtSelection.value == null || rtSelection.value === '') return
  const existingId = extractUuid(rtSelection.value)
  if (existingId) {
    syncRtId(existingId)
    return
  }
  const num = parseRwRtNumber(rtSelection.value)
  if (!num) return
  savingRt.value = true
  kelurahanError.value = ''
  try {
    const { data } = await api.post('/rt', { rw_id: selectedRwId.value, number: num })
    rtSelection.value = { ...data, label: data.label || `RT ${data.number}` }
    syncRtId(data.id)
    await loadRtList()
  } catch {
    kelurahanError.value = 'Gagal menambah RT.'
  } finally {
    savingRt.value = false
  }
}

async function ensureRtSelected() {
  await commitRwInput()
  await commitRtInput()
  const id = syncRtId(rtSelection.value) || extractUuid(props.modelValue)
  if (id) emit('update:modelValue', id)
  return id
}

defineExpose({ ensureRtSelected })

watch(
  () => props.modelValue,
  (val) => {
    if (!val) rtSelection.value = null
  },
)

loadProvinsi()
</script>
