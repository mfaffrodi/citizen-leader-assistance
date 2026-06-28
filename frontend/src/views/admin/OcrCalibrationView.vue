<template>
  <v-container>
    <h2 class="mb-2">Kalibrasi OCR KK</h2>
    <v-alert type="info" density="compact" class="mb-4">
      Gambar kotak area langsung di foto referensi KK. Blok alamat & wilayah di atas,
      blok tabel anggota di bawahnya (kolom-kolom menyambung ke semua baris).
    </v-alert>

    <v-expansion-panels class="mb-4">
      <v-expansion-panel title="Referensi isi Kartu Keluarga (Disdukcapil)">
        <v-expansion-panel-text>
          <v-row dense>
            <v-col cols="12" md="6">
              <div class="text-subtitle-2 mb-1">Bagian Identitas Keluarga</div>
              <ul class="text-body-2 pl-4">
                <li>Nomor Kartu Keluarga (16 digit)</li>
                <li>Nama Kepala Keluarga</li>
                <li>Alamat lengkap: jalan, RT/RW, Kelurahan/Desa, Kecamatan, Kabupaten/Kota, Provinsi, Kode Pos</li>
              </ul>
            </v-col>
            <v-col cols="12" md="6">
              <div class="text-subtitle-2 mb-1">Tabel Anggota Keluarga (per baris)</div>
              <ul class="text-body-2 pl-4">
                <li>No urut, Nama Lengkap, NIK</li>
                <li>Jenis Kelamin, Tempat/Tanggal Lahir</li>
                <li>Agama, Pendidikan, Jenis Pekerjaan</li>
                <li>Golongan Darah, Status Perkawinan</li>
                <li>Status Hubungan dalam Keluarga, Kewarganegaraan</li>
                <li>No. Paspor, No. KITAP/KITAS (jika ada)</li>
              </ul>
              <p class="text-caption mt-2">
                Saat ini OCR otomatis mengekstrak: NIK, nama, hubungan, jenis kelamin, tempat/tgl lahir, agama, pekerjaan, status perkawinan.
              </p>
            </v-col>
          </v-row>
        </v-expansion-panel-text>
      </v-expansion-panel>
    </v-expansion-panels>

    <v-card class="pa-4 mb-4">
      <v-card-title class="text-subtitle-1">Gambar Referensi</v-card-title>
      <v-file-input
        v-model="referenceFile"
        label="Upload contoh foto KK"
        accept="image/*"
        prepend-icon="mdi-image"
        @update:model-value="uploadReference"
      />
    </v-card>

    <v-card v-if="referenceUrl" class="pa-4 mb-4">
      <v-card-title class="text-subtitle-1">Atur Area OCR (Visual)</v-card-title>
      <RegionEditor v-model:regions="regions" :image-src="referenceUrl" />
      <v-row class="mt-4">
        <v-col cols="12" sm="4">
          <v-text-field
            v-model.number="regions.aspect_ratio"
            label="Rasio aspek template (untuk crop user)"
            type="number"
            step="0.01"
          />
        </v-col>
      </v-row>
      <v-btn color="primary" :loading="saving" class="mt-2" @click="saveRegions">Simpan Template</v-btn>
    </v-card>

    <v-alert v-if="msg" :type="msgType" class="mt-4">{{ msg }}</v-alert>
  </v-container>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '@/api'
import RegionEditor from '@/components/RegionEditor.vue'

const referenceFile = ref(null)
const referenceUrl = ref('')
const regions = ref(defaultRegions())
const saving = ref(false)
const msg = ref('')
const msgType = ref('success')

function defaultRegions() {
  return {
    aspect_ratio: 1.3753,
    no_kk: { x: 0.28, y: 0.058, w: 0.48, h: 0.042 },
    nama_kepala_keluarga: { x: 0.268, y: 0.105, w: 0.38, h: 0.025 },
    alamat: { x: 0.12, y: 0.117, w: 0.50, h: 0.025 },
    rt_rw: { x: 0.24, y: 0.135, w: 0.18, h: 0.025 },
    kelurahan: { x: 0.70, y: 0.110, w: 0.25, h: 0.025 },
    kecamatan: { x: 0.50, y: 0.122, w: 0.22, h: 0.025 },
    kabupaten: { x: 0.72, y: 0.140, w: 0.22, h: 0.025 },
    provinsi: { x: 0.70, y: 0.155, w: 0.25, h: 0.025 },
    kode_pos: { x: 0.24, y: 0.150, w: 0.14, h: 0.025 },
    members_table: { x: 0.015, y: 0.19, w: 0.97, h: 0.255 },
    hubungan_table: { x: 0.015, y: 0.445, w: 0.97, h: 0.525 },
    members: {
      max_rows: 12,
      start_y: 0.234,
      row_height: 0.018,
      hubungan_start_y: 0.498,
      nama: { x: 0.04, w: 0.16 },
      nik: { x: 0.22, w: 0.095 },
      jenis_kelamin: { x: 0.318, w: 0.05 },
      tempat_lahir: { x: 0.365, w: 0.10 },
      tanggal_lahir: { x: 0.508, w: 0.08 },
      agama: { x: 0.553, w: 0.06 },
      pekerjaan: { x: 0.775, w: 0.14 },
      hubungan: { x: 0.15, w: 0.14 },
    },
  }
}

async function loadTemplate() {
  const { data } = await api.get('/admin/ocr-template')
  if (data.regions) regions.value = data.regions
  if (data.reference_filename) {
    try {
      const imgRes = await api.get('/admin/ocr-template/reference', { responseType: 'blob' })
      referenceUrl.value = URL.createObjectURL(imgRes.data)
    } catch {
      referenceUrl.value = ''
    }
  }
}

async function uploadReference(file) {
  const f = Array.isArray(file) ? file[0] : file
  if (!f) return
  const fd = new FormData()
  fd.append('file', f)
  await api.post('/admin/ocr-template/reference', fd)
  referenceUrl.value = URL.createObjectURL(f)
  msg.value = 'Gambar referensi diupload'
  msgType.value = 'success'
}

async function saveRegions() {
  saving.value = true
  msg.value = ''
  try {
    await api.put('/admin/ocr-template', { regions: regions.value })
    msg.value = 'Template OCR berhasil disimpan'
    msgType.value = 'success'
  } catch (e) {
    msg.value = e.response?.data?.detail || 'Gagal menyimpan template'
    msgType.value = 'error'
  } finally {
    saving.value = false
  }
}

onMounted(loadTemplate)
</script>
