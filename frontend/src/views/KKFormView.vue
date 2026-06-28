<template>
  <v-container>
    <v-card class="pa-4">
      <v-card-title>{{ isEdit ? 'Edit KK' : 'Tambah KK' }}</v-card-title>
      <v-card-text>
        <v-form autocomplete="off" @submit.prevent="save">
          <v-row>
            <v-col cols="12" md="6">
              <v-text-field v-model="form.no_kk" label="Nomor KK" maxlength="16" autocomplete="off" required />
              <v-textarea
                v-model="form.alamat"
                label="Alamat"
                rows="2"
                name="wk-kk-alamat"
                :autocomplete="AC.kkAlamat"
              />
              <WilayahRwRtPicker ref="wilayahPickerRef" v-model="form.rt_id" />

              <v-switch
                v-model="hasLocation"
                label="Tambah lokasi"
                color="primary"
                hide-details
                class="mt-2"
                @update:model-value="onLocationToggle"
              />
            </v-col>
            <v-col v-if="hasLocation" cols="12" md="6">
              <v-text-field
                v-model.number="form.latitude"
                label="Latitude"
                type="number"
                step="any"
                prepend-inner-icon="mdi-map-marker"
              />
              <v-text-field
                v-model.number="form.longitude"
                label="Longitude"
                type="number"
                step="any"
                prepend-inner-icon="mdi-map-marker-outline"
              />
              <MapPicker v-model:latitude="form.latitude" v-model:longitude="form.longitude" />
              <v-btn
                v-if="form.latitude != null || form.longitude != null"
                variant="text"
                size="small"
                color="error"
                prepend-icon="mdi-map-marker-off"
                class="mt-1"
                @click="clearLocation"
              >
                Hapus lokasi
              </v-btn>
            </v-col>
          </v-row>

          <v-divider class="my-4" />
          <h3 class="mb-2">Anggota Keluarga</h3>
          <v-card
            v-for="(w, i) in form.warga"
            :key="i"
            variant="outlined"
            class="pa-3 mb-3"
          >
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="text-subtitle-2">Anggota {{ i + 1 }}</div>
              <v-btn icon="mdi-delete" color="error" variant="text" @click="form.warga.splice(i, 1)" />
            </div>
            <v-text-field v-model="w.nik" label="NIK" maxlength="16" />
            <v-text-field v-model="w.nama" label="Nama" />
            <v-select
              v-model="w.hubungan_keluarga"
              :items="hubunganOptions"
              label="Hubungan Keluarga"
              clearable
            />
            <v-select v-model="w.jenis_kelamin" :items="['Laki-laki', 'Perempuan']" label="Jenis Kelamin" clearable />
          </v-card>
          <v-btn variant="outlined" prepend-icon="mdi-plus" @click="form.warga.push({ nik: '', nama: '', hubungan_keluarga: '', jenis_kelamin: '' })">Tambah Anggota</v-btn>

          <div class="mt-4">
            <v-btn type="submit" color="primary" :loading="loading">Simpan</v-btn>
            <v-btn variant="text" to="/kk" class="ml-2">Batal</v-btn>
          </div>
        </v-form>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MapPicker from '@/components/MapPicker.vue'
import WilayahRwRtPicker from '@/components/WilayahRwRtPicker.vue'
import { AC } from '@/constants/autocomplete'
import { extractUuid } from '@/utils/uuid'
import api from '@/api'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const loading = ref(false)
const hasLocation = ref(false)
const wilayahPickerRef = ref(null)
const hubunganOptions = [
  'Kepala Keluarga',
  'Istri',
  'Suami',
  'Anak',
  'Menantu',
  'Cucu',
  'Orang Tua',
  'Mertua',
  'Famili Lain',
  'Pembantu',
  'Lainnya',
]
const form = ref({
  no_kk: '',
  alamat: '',
  rt_id: null,
  latitude: null,
  longitude: null,
  warga: [{ nik: '', nama: '', hubungan_keluarga: 'Kepala Keluarga', jenis_kelamin: '' }],
})

function onLocationToggle(enabled) {
  if (!enabled) clearLocation()
}

function clearLocation() {
  form.value.latitude = null
  form.value.longitude = null
}

function buildPayload() {
  const payload = { ...form.value }
  if (!hasLocation.value) {
    payload.latitude = null
    payload.longitude = null
  }
  return payload
}

onMounted(async () => {
  if (isEdit.value) {
    const { data } = await api.get(`/kk/${route.params.id}`)
    form.value = { ...data, warga: data.warga.length ? data.warga : form.value.warga }
    hasLocation.value = data.latitude != null && data.longitude != null
  }
})

async function save() {
  loading.value = true
  try {
    if (wilayahPickerRef.value?.ensureRtSelected) {
      await wilayahPickerRef.value.ensureRtSelected()
    }
    const payload = buildPayload()
    payload.rt_id = extractUuid(payload.rt_id)
    if (!payload.rt_id) {
      loading.value = false
      return
    }
    if (isEdit.value) {
      const { warga, ...update } = payload
      await api.patch(`/kk/${route.params.id}`, update)
    } else {
      await api.post('/kk', payload)
    }
    router.push('/kk')
  } finally {
    loading.value = false
  }
}
</script>

<style>
.leaflet-container { z-index: 0; }
</style>
