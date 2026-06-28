<template>
  <v-container>
    <v-row>
      <v-col cols="12" md="6">
        <v-card class="pa-4 mb-4">
          <v-card-title>Upload dari Perangkat</v-card-title>
          <v-card-text>
            <v-tabs v-model="uploadMode" color="primary" class="mb-4">
              <v-tab value="single" prepend-icon="mdi-file-image">Satu File</v-tab>
              <v-tab value="batch" prepend-icon="mdi-file-multiple">Batch</v-tab>
            </v-tabs>

            <v-window v-model="uploadMode">
              <v-window-item value="single">
                <v-file-input
                  v-model="file"
                  label="Pilih foto KK"
                  accept="image/*,application/pdf"
                  capture="environment"
                  prepend-icon="mdi-camera"
                  show-size
                  class="mt-2"
                />
                <v-btn color="primary" :loading="uploading" :disabled="!hasSingleFile" class="mt-2" @click="startSingleUpload">
                  Upload & OCR
                </v-btn>
              </v-window-item>

              <v-window-item value="batch">
                <v-file-input
                  v-model="batchFiles"
                  label="Pilih banyak foto KK"
                  accept="image/*,application/pdf"
                  prepend-icon="mdi-folder-multiple-image"
                  multiple
                  show-size
                  chips
                  class="mt-2"
                />
                <v-btn
                  color="primary"
                  :loading="uploading"
                  :disabled="!hasBatchFiles"
                  prepend-icon="mdi-upload-multiple"
                  class="mt-2"
                  @click="uploadBatch"
                >
                  Upload Batch & OCR
                </v-btn>
              </v-window-item>
            </v-window>

            <v-alert v-if="uploadMsg" :type="uploadMsgType" density="compact" class="mt-4">{{ uploadMsg }}</v-alert>
          </v-card-text>
        </v-card>

        <v-card class="pa-4">
          <v-card-title>Import dari Google Drive</v-card-title>
          <v-card-text>
            <v-alert v-if="!gdriveStatus.configured" type="warning" density="compact" class="mb-4">
              Google OAuth belum dikonfigurasi di server. Admin harus mengisi
              <code>GOOGLE_CLIENT_ID</code> dan <code>GOOGLE_CLIENT_SECRET</code> di env.
            </v-alert>

            <template v-else>
              <v-alert v-if="gdriveStatus.connected" type="success" density="compact" class="mb-4">
                Terhubung sebagai <strong>{{ gdriveStatus.email }}</strong>
              </v-alert>
              <v-alert v-else type="info" density="compact" class="mb-4">
                Hubungkan akun Google Drive Anda untuk menjelajah dan memilih folder sumber import.
              </v-alert>

              <div class="d-flex flex-wrap ga-2 mb-4">
                <v-btn
                  v-if="!gdriveStatus.connected"
                  color="secondary"
                  prepend-icon="mdi-google-drive"
                  :loading="connecting"
                  @click="connectGdrive"
                >
                  Hubungkan Google Drive
                </v-btn>
                <v-btn
                  v-if="gdriveStatus.connected"
                  variant="text"
                  @click="disconnectGdrive"
                >
                  Putuskan
                </v-btn>
              </div>

              <template v-if="gdriveStatus.connected">
                <v-text-field
                  v-model="folderUrl"
                  label="Atau tempel link folder GDrive"
                  hint="https://drive.google.com/drive/folders/..."
                  prepend-inner-icon="mdi-link"
                  class="mb-4"
                  @keyup.enter="useFolderUrl"
                />
                <v-btn
                  v-if="folderUrl"
                  variant="outlined"
                  size="small"
                  class="mb-4"
                  @click="useFolderUrl"
                >
                  Gunakan link folder
                </v-btn>

                <v-divider class="mb-4" />

                <div class="text-subtitle-2 mb-2">Jelajahi folder</div>
                <v-breadcrumbs :items="breadcrumbs" density="compact" class="px-0 mb-2">
                  <template #item="{ item }">
                    <v-breadcrumbs-item
                      :disabled="item.disabled"
                      class="text-caption"
                      @click="!item.disabled && openFolder(item.id, item.title)"
                    >
                      {{ item.title }}
                    </v-breadcrumbs-item>
                  </template>
                </v-breadcrumbs>

                <v-btn
                  variant="tonal"
                  color="primary"
                  size="small"
                  prepend-icon="mdi-check"
                  class="mb-3"
                  :disabled="loadingFolders"
                  @click="selectCurrentFolder"
                >
                  Pilih folder ini: {{ currentFolderName }}
                </v-btn>

                <v-list v-if="folders.length" density="compact" class="border rounded mb-4">
                  <v-list-item
                    v-for="folder in folders"
                    :key="folder.id"
                    :title="folder.name"
                    prepend-icon="mdi-folder"
                    append-icon="mdi-chevron-right"
                    @click="openFolder(folder.id, folder.name)"
                  />
                </v-list>
                <v-alert v-else-if="!loadingFolders" type="info" density="compact" class="mb-4">
                  Tidak ada subfolder di lokasi ini.
                </v-alert>
                <v-progress-linear v-if="loadingFolders" indeterminate class="mb-4" />
              </template>

              <v-text-field
                v-if="selectedFolder"
                :model-value="selectedFolder.name"
                label="Folder terpilih"
                readonly
                prepend-inner-icon="mdi-folder-check"
                class="mt-2"
              />

              <v-btn
                color="primary"
                :loading="gdriveLoading"
                :disabled="!selectedFolder"
                prepend-icon="mdi-cloud-download"
                class="mt-2"
                @click="importGdrive"
              >
                Import Batch
              </v-btn>
            </template>

            <v-alert v-if="gdriveMsg" :type="gdriveMsgType" density="compact" class="mt-4">{{ gdriveMsg }}</v-alert>
          </v-card-text>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <v-card class="pa-4 mb-4">
          <v-card-title class="d-flex align-center">
            <span>Status Import</span>
            <v-spacer />
            <v-btn variant="text" size="small" @click="loadJobs">Refresh</v-btn>
          </v-card-title>
          <v-list v-if="jobs.length" density="compact">
            <v-list-item v-for="job in jobs" :key="job.job_id">
              <v-list-item-title>{{ job.filename }}</v-list-item-title>
              <template #append>
                <v-chip :color="statusColor(job.status)" size="small">{{ job.status }}</v-chip>
              </template>
            </v-list-item>
          </v-list>
          <v-alert v-else type="info" density="compact">Belum ada riwayat import.</v-alert>
        </v-card>

        <v-card class="pa-4">
          <v-card-title class="d-flex align-center">
            <span>Draft OCR (Review)</span>
            <v-spacer />
            <v-btn variant="text" size="small" @click="loadDrafts">Refresh</v-btn>
          </v-card-title>
          <v-list v-if="drafts.length">
            <v-list-item
              v-for="draft in drafts"
              :key="draft.id"
              :title="draft.filename"
              :subtitle="`No KK: ${draft.fields?.no_kk || 'belum terdeteksi'}`"
              prepend-icon="mdi-file-document-edit"
              @click="openReview(draft)"
            >
              <template #append>
                <div class="d-flex align-center flex-shrink-0" @click.stop>
                  <v-tooltip text="Kalibrasi Ulang" location="top">
                    <template #activator="{ props: tip }">
                      <v-btn
                        v-bind="tip"
                        icon="mdi-crop-rotate"
                        size="small"
                        variant="text"
                        color="primary"
                        :loading="realignDraftId === draft.id"
                        :disabled="!!reocrDraftId"
                        @click="startDraftRealign(draft)"
                      />
                    </template>
                  </v-tooltip>
                  <v-tooltip text="OCR Ulang" location="top">
                    <template #activator="{ props: tip }">
                      <v-btn
                        v-bind="tip"
                        icon="mdi-text-recognition"
                        size="small"
                        variant="text"
                        color="secondary"
                        :loading="reocrDraftId === draft.id"
                        :disabled="!!realignDraftId"
                        @click="rerunDraftOcr(draft)"
                      />
                    </template>
                  </v-tooltip>
                  <v-tooltip text="Hapus" location="top">
                    <template #activator="{ props: tip }">
                      <v-btn
                        v-bind="tip"
                        icon="mdi-delete-outline"
                        size="small"
                        variant="text"
                        color="error"
                        :loading="deletingDraftId === draft.id"
                        :disabled="!!realignDraftId || !!reocrDraftId"
                        @click="deleteDraft(draft)"
                      />
                    </template>
                  </v-tooltip>
                </div>
              </template>
            </v-list-item>
          </v-list>
          <v-alert v-else type="info" density="compact">Belum ada draft OCR.</v-alert>
        </v-card>
      </v-col>
    </v-row>

    <v-dialog v-model="alignDialog" max-width="900" persistent @after-enter="onAlignDialogReady">
      <v-card>
        <v-card-title>{{ alignDraft ? 'Kalibrasi Ulang Foto KK' : 'Selaraskan Foto KK' }}</v-card-title>
        <v-card-text class="pt-2">
          <PhotoAligner
            v-if="alignDialog && alignFile"
            :key="alignSessionKey"
            ref="alignerRef"
            :file="alignFile"
            :aspect-ratio="templateAspect"
            :regions="templateRegions"
            :confirm-label="alignDraft ? 'Simpan & OCR Ulang' : 'Konfirmasi & Upload'"
          />
        </v-card-text>
        <v-card-actions>
          <v-btn @click="cancelAlign">Batal</v-btn>
          <v-btn color="primary" :loading="uploading" @click="confirmAlignUpload">
            {{ alignDraft ? 'Simpan & OCR Ulang' : 'Konfirmasi & Upload' }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="reviewDialog" max-width="860" persistent scrollable>
      <v-card v-if="activeDraft">
        <v-card-title>Review OCR — {{ activeDraft.filename }}</v-card-title>

        <div class="review-viewer-pane">
          <PhotoAligner
            v-if="reviewImageFile && reviewDialog"
            :key="reviewImageKey"
            :file="reviewImageFile"
            :aspect-ratio="templateAspect"
            viewer-mode
          />
          <div v-else-if="reviewImageLoading" class="review-viewer-loading pa-6 text-center">
            <v-progress-circular indeterminate color="primary" size="32" />
            <p class="text-caption mt-2 mb-0">Memuat foto sumber...</p>
          </div>
          <v-alert
            v-else-if="reviewImageError"
            type="warning"
            density="compact"
            variant="tonal"
            class="ma-3"
          >
            {{ reviewImageError }}
          </v-alert>
        </div>

        <v-divider />

        <v-card-text class="review-form-body">
          <v-form autocomplete="off">
          <v-text-field v-model="commitForm.no_kk" label="No. KK" autocomplete="off" :class="lowConf('no_kk')" />
          <v-textarea
            v-model="commitForm.alamat"
            label="Alamat"
            rows="3"
            name="wk-kk-alamat"
            :autocomplete="AC.kkAlamat"
            :class="lowConf('alamat')"
          />
          <WilayahRwRtPicker ref="wilayahPickerRef" v-model="commitForm.rt_id" />
          <v-alert v-if="reviewError" type="error" density="compact" class="mt-2">{{ reviewError }}</v-alert>
          </v-form>
          <v-divider class="my-4" />
          <div class="text-subtitle-1 mb-2">Anggota Keluarga</div>
          <v-card
            v-for="(w, i) in commitForm.warga"
            :key="i"
            variant="outlined"
            class="pa-3 mb-3"
          >
            <div class="text-subtitle-2 mb-2">Anggota {{ i + 1 }}</div>
            <v-text-field v-model="w.nik" label="NIK" maxlength="16" />
            <v-text-field v-model="w.nama" label="Nama" />
            <v-select
              v-model="w.hubungan_keluarga"
              :items="hubunganOptions"
              label="Hubungan Keluarga"
              clearable
            />
          </v-card>
        </v-card-text>
        <v-card-actions>
          <v-btn @click="reviewDialog = false">Batal</v-btn>
          <v-btn color="primary" :loading="committing" @click="commitDraft">Simpan ke Database</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '@/api'
import PhotoAligner from '@/components/PhotoAligner.vue'
import WilayahRwRtPicker from '@/components/WilayahRwRtPicker.vue'
import { AC } from '@/constants/autocomplete'
import { extractUuid } from '@/utils/uuid'

const file = ref(null)
const batchFiles = ref([])
const uploadMode = ref('single')
const uploading = ref(false)
const uploadMsg = ref('')
const uploadMsgType = ref('info')
const alignDialog = ref(false)
const alignFile = ref(null)
const alignDraft = ref(null)
const alignSessionKey = ref(0)
const alignerRef = ref(null)
const templateAspect = ref(1.414)
const templateRegions = ref({})
const hasOcrTemplate = ref(false)
const gdriveLoading = ref(false)
const connecting = ref(false)
const loadingFolders = ref(false)
const jobs = ref([])
const drafts = ref([])
const deletingDraftId = ref(null)
const realignDraftId = ref(null)
const reocrDraftId = ref(null)
const reviewDialog = ref(false)
const activeDraft = ref(null)
const reviewImageFile = ref(null)
const reviewImageKey = ref(0)
const reviewImageLoading = ref(false)
const reviewImageError = ref('')
const committing = ref(false)
const reviewError = ref('')
const wilayahPickerRef = ref(null)
const commitForm = ref({ no_kk: '', alamat: '', rt_id: null, warga: [] })
const gdriveStatus = ref({ configured: false, connected: false, email: null })
const selectedFolder = ref(null)
const gdriveMsg = ref('')
const gdriveMsgType = ref('info')
const folderUrl = ref('')
const currentParentId = ref('root')
const currentFolderName = ref('Drive Saya')
const folderTrail = ref([{ id: 'root', name: 'Drive Saya' }])
const folders = ref([])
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
const route = useRoute()
const router = useRouter()

const breadcrumbs = computed(() =>
  folderTrail.value.map((item, index) => ({
    id: item.id,
    title: item.name,
    disabled: index === folderTrail.value.length - 1,
  })),
)

const hasSingleFile = computed(() => {
  if (!file.value) return false
  return Array.isArray(file.value) ? file.value.length > 0 : true
})

const hasBatchFiles = computed(() => {
  if (!batchFiles.value) return false
  return Array.isArray(batchFiles.value) ? batchFiles.value.length > 0 : true
})

function normalizeFiles(input) {
  if (!input) return []
  return Array.isArray(input) ? input : [input]
}

function statusColor(s) {
  return { pending: 'warning', processing: 'info', done: 'success', failed: 'error' }[s] || 'grey'
}

function lowConf(field) {
  const c = activeDraft.value?.confidence?.[field]
  return c !== undefined && c < 0.6 ? 'bg-yellow-lighten-4' : ''
}

async function loadGdriveStatus() {
  const { data } = await api.get('/import/gdrive/status')
  gdriveStatus.value = data
  if (data.connected) await loadFolders(currentParentId.value)
}

async function loadFolders(parentId = 'root') {
  loadingFolders.value = true
  try {
    const { data } = await api.get('/import/gdrive/folders', { params: { parent_id: parentId } })
    currentParentId.value = data.parent_id
    currentFolderName.value = data.parent_name
    folders.value = data.folders
  } catch (e) {
    gdriveMsg.value = e.response?.data?.detail || 'Gagal memuat folder'
    gdriveMsgType.value = 'error'
  } finally {
    loadingFolders.value = false
  }
}

async function openFolder(id, name) {
  const idx = folderTrail.value.findIndex((item) => item.id === id)
  if (idx >= 0) {
    folderTrail.value = folderTrail.value.slice(0, idx + 1)
  } else {
    folderTrail.value.push({ id, name })
  }
  await loadFolders(id)
}

function selectCurrentFolder() {
  selectedFolder.value = { id: currentParentId.value, name: currentFolderName.value }
  gdriveMsg.value = `Folder "${currentFolderName.value}" dipilih`
  gdriveMsgType.value = 'success'
}

function useFolderUrl() {
  if (!folderUrl.value.trim()) return
  selectedFolder.value = { id: null, name: folderUrl.value.trim(), url: folderUrl.value.trim() }
  gdriveMsg.value = 'Link folder akan digunakan saat import'
  gdriveMsgType.value = 'info'
}

async function loadJobs() {
  const { data } = await api.get('/import/jobs')
  jobs.value = data
}

async function loadDrafts() {
  const { data } = await api.get('/import/drafts')
  drafts.value = data
  if (route.params.draftId) openReview(data.find((d) => d.id === route.params.draftId))
}

async function deleteDraft(draft) {
  if (!draft?.id) return
  if (!window.confirm(`Hapus draft "${draft.filename}"?`)) return
  deletingDraftId.value = draft.id
  try {
    await api.delete(`/import/drafts/${draft.id}`)
    if (activeDraft.value?.id === draft.id) {
      reviewDialog.value = false
      activeDraft.value = null
    }
    await loadDrafts()
    await loadJobs()
    uploadMsg.value = 'Draft dihapus'
    uploadMsgType.value = 'success'
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || 'Gagal menghapus draft'
    uploadMsgType.value = 'error'
  } finally {
    deletingDraftId.value = null
  }
}

async function startDraftRealign(draft) {
  if (!draft?.id) return
  if (/\.pdf$/i.test(draft.filename || '')) {
    uploadMsg.value = 'Kalibrasi ulang hanya untuk foto (JPG/PNG), bukan PDF'
    uploadMsgType.value = 'warning'
    return
  }
  realignDraftId.value = draft.id
  try {
    const { data } = await api.get(`/import/drafts/${draft.id}/image`, { responseType: 'blob' })
    alignDraft.value = draft
    alignFile.value = new File([data], draft.filename, { type: data.type || 'image/jpeg' })
    alignSessionKey.value += 1
    alignDialog.value = true
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || 'Gagal memuat foto draft'
    uploadMsgType.value = 'error'
  } finally {
    realignDraftId.value = null
  }
}

async function rerunDraftOcr(draft) {
  if (!draft?.id) return
  reocrDraftId.value = draft.id
  uploadMsg.value = ''
  try {
    const { data } = await api.post(`/import/drafts/${draft.id}/re-ocr`)
    await loadDrafts()
    if (activeDraft.value?.id === draft.id) {
      openReview(data)
    }
    uploadMsg.value = `OCR ulang selesai — ${data.fields?.no_kk || 'No KK belum terdeteksi'}`
    uploadMsgType.value = 'success'
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || 'OCR ulang gagal'
    uploadMsgType.value = 'error'
  } finally {
    reocrDraftId.value = null
  }
}

function extractRtId(value) {
  return extractUuid(value)
}

function formatCommitError(detail) {
  if (!detail) return 'Gagal menyimpan'
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const rtErr = detail.find((d) => (d.loc || []).includes('rt_id'))
    if (rtErr) return 'RT wajib dipilih. Lengkapi Provinsi → Kelurahan → RW → RT.'
    const nikErr = detail.find((d) => (d.loc || []).includes('nik'))
    if (nikErr) return 'NIK anggota keluarga harus 16 digit.'
    return detail.map((d) => d.msg).join('; ')
  }
  return 'Gagal menyimpan'
}

function openReview(draft) {
  if (!draft) return
  reviewError.value = ''
  activeDraft.value = draft
  commitForm.value = {
    no_kk: draft.fields?.no_kk || '',
    alamat: draft.fields?.alamat || '',
    rt_id: null,
    warga: draft.warga_drafts?.length ? draft.warga_drafts : [{ nik: '', nama: '', hubungan_keluarga: '' }],
  }
  reviewImageFile.value = null
  reviewImageError.value = ''
  reviewImageKey.value += 1
  reviewDialog.value = true
  loadReviewImage(draft)
}

async function loadReviewImage(draft) {
  if (!draft?.id) return
  if (/\.pdf$/i.test(draft.filename || '')) {
    reviewImageError.value = 'Pratinjau foto tidak tersedia untuk file PDF'
    return
  }
  reviewImageLoading.value = true
  try {
    const { data } = await api.get(`/import/drafts/${draft.id}/image`, { responseType: 'blob' })
    reviewImageFile.value = new File([data], draft.filename, { type: data.type || 'image/jpeg' })
  } catch (e) {
    reviewImageError.value = e.response?.data?.detail || 'Gagal memuat foto draft'
  } finally {
    reviewImageLoading.value = false
  }
}

function isImageFile(f) {
  return f && (f.type?.startsWith('image/') || /\.(jpe?g|png|webp|heic)$/i.test(f.name || ''))
}

async function loadOcrTemplate() {
  try {
    const { data } = await api.get('/ocr-template/active')
    templateAspect.value = data.aspect_ratio || 1.414
    templateRegions.value = data.regions || {}
    hasOcrTemplate.value = Boolean(data.regions)
  } catch {
    hasOcrTemplate.value = false
    templateRegions.value = {}
  }
}

function startSingleUpload() {
  const files = normalizeFiles(file.value)
  if (!files.length) return
  const f = files[0]
  if (isImageFile(f)) {
    alignFile.value = f
    alignSessionKey.value += 1
    alignDialog.value = true
    return
  }
  uploadSingle(f)
}

function onAlignDialogReady() {
  setTimeout(() => alignerRef.value?.refresh?.(), 50)
  setTimeout(() => alignerRef.value?.refresh?.(), 250)
}

function cancelAlign() {
  alignDialog.value = false
  alignFile.value = null
  alignDraft.value = null
}

async function confirmAlignUpload() {
  if (!alignerRef.value) return
  uploading.value = true
  try {
    const blob = await alignerRef.value.exportAligned()
    if (!blob) throw new Error('Gagal menyelaraskan foto')
    const baseName = alignFile.value?.name?.replace(/\.[^.]+$/, '') || 'kk'
    const aligned = new File([blob], `${baseName}-aligned.jpg`, { type: 'image/jpeg' })

    if (alignDraft.value) {
      const fd = new FormData()
      fd.append('file', aligned)
      const { data } = await api.post(`/import/drafts/${alignDraft.value.id}/realign`, fd)
      await loadDrafts()
      alignDialog.value = false
      alignFile.value = null
      alignDraft.value = null
      uploadMsg.value = 'Kalibrasi ulang & OCR selesai'
      uploadMsgType.value = 'success'
      openReview(data)
      return
    }

    await uploadSingle(aligned)
    alignDialog.value = false
    alignFile.value = null
    file.value = null
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || e.message || 'Upload gagal'
    uploadMsgType.value = 'error'
  } finally {
    uploading.value = false
  }
}

async function uploadSingle(inputFile) {
  const files = inputFile ? [inputFile] : normalizeFiles(file.value)
  if (!files.length) return
  uploading.value = true
  uploadMsg.value = ''
  try {
    const fd = new FormData()
    fd.append('file', files[0])
    await api.post('/import/upload', fd)
    if (!inputFile) file.value = null
    uploadMsg.value = 'File berhasil diupload, OCR sedang diproses'
    uploadMsgType.value = 'success'
    await loadJobs()
    setTimeout(loadDrafts, 3000)
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || 'Upload gagal'
    uploadMsgType.value = 'error'
  } finally {
    uploading.value = false
  }
}

async function uploadBatch() {
  const files = normalizeFiles(batchFiles.value)
  if (!files.length) return
  uploading.value = true
  uploadMsg.value = ''
  try {
    const fd = new FormData()
    for (const f of files) fd.append('files', f)
    const { data } = await api.post('/import/upload/batch', fd)
    batchFiles.value = []
    uploadMsg.value = `${data.uploaded} file berhasil diupload, OCR sedang diproses`
    uploadMsgType.value = 'success'
    await loadJobs()
    setTimeout(loadDrafts, 5000)
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || 'Upload batch gagal'
    uploadMsgType.value = 'error'
  } finally {
    uploading.value = false
  }
}

async function connectGdrive() {
  connecting.value = true
  gdriveMsg.value = ''
  try {
    const { data } = await api.get('/import/gdrive/connect')
    window.location.href = data.url
  } catch (e) {
    gdriveMsg.value = e.response?.data?.detail || 'Gagal menghubungkan Google Drive'
    gdriveMsgType.value = 'error'
    connecting.value = false
  }
}

async function disconnectGdrive() {
  await api.delete('/import/gdrive/disconnect')
  selectedFolder.value = null
  folderUrl.value = ''
  folderTrail.value = [{ id: 'root', name: 'Drive Saya' }]
  folders.value = []
  await loadGdriveStatus()
  gdriveMsg.value = 'Google Drive diputuskan'
  gdriveMsgType.value = 'info'
}

async function importGdrive() {
  if (!selectedFolder.value) return
  gdriveLoading.value = true
  gdriveMsg.value = ''
  try {
    const payload = selectedFolder.value.url
      ? { folder_url: selectedFolder.value.url }
      : { folder_id: selectedFolder.value.id }
    const { data } = await api.post('/import/gdrive', payload)
    gdriveMsg.value = `${data.imported} file diimpor dari folder`
    gdriveMsgType.value = 'success'
    await loadJobs()
    setTimeout(loadDrafts, 5000)
  } catch (e) {
    gdriveMsg.value = e.response?.data?.detail || 'Import gagal'
    gdriveMsgType.value = 'error'
  } finally {
    gdriveLoading.value = false
  }
}

async function commitDraft() {
  reviewError.value = ''
  if (wilayahPickerRef.value?.ensureRtSelected) {
    await wilayahPickerRef.value.ensureRtSelected()
  }
  const rtId = extractRtId(commitForm.value.rt_id)
  if (!rtId) {
    reviewError.value = 'RT wajib dipilih. Pilih dari daftar atau ketik nomor RW/RT (tekan Enter atau klik di luar field).'
    return
  }
  committing.value = true
  try {
    await api.post(`/import/drafts/${activeDraft.value.id}/commit`, {
      ...commitForm.value,
      rt_id: rtId,
    })
    reviewDialog.value = false
    await loadDrafts()
  } catch (e) {
    reviewError.value = formatCommitError(e.response?.data?.detail)
  } finally {
    committing.value = false
  }
}

onMounted(async () => {
  await loadOcrTemplate()
  await loadGdriveStatus()
  await loadJobs()
  await loadDrafts()

  const gdriveParam = route.query.gdrive
  if (gdriveParam === 'connected') {
    gdriveMsg.value = 'Google Drive berhasil dihubungkan'
    gdriveMsgType.value = 'success'
    await loadGdriveStatus()
    router.replace({ query: {} })
  } else if (gdriveParam === 'error') {
    gdriveMsg.value = 'Gagal menghubungkan Google Drive'
    gdriveMsgType.value = 'error'
    router.replace({ query: {} })
  }
})
</script>

<style scoped>
.review-viewer-pane {
  flex-shrink: 0;
  background: #f5f5f5;
  padding: 8px 12px 4px;
}

.review-viewer-loading {
  min-height: 120px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.review-form-body {
  padding-top: 16px !important;
}
</style>
