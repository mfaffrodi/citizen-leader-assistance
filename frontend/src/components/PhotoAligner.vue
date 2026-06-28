<template>
  <div class="photo-aligner">
    <div ref="outerEl" class="aligner-stage-outer">
    <div
      ref="containerEl"
      class="aligner-stage"
      :style="stageStyle"
      @mousedown="onPointerDown"
      @mousemove="onPointerMove"
      @mouseup="onPointerUp"
      @mouseleave="onPointerUp"
      @wheel.prevent="onWheel"
      @touchstart.prevent="onTouchStart"
      @touchmove.prevent="onTouchMove"
      @touchend.prevent="onTouchEnd"
      @touchcancel.prevent="onTouchEnd"
    >
      <div v-if="userPreviewUrl" class="photo-layer">
        <img
          ref="userImgEl"
          :src="userPreviewUrl"
          class="user-photo"
          :style="userPhotoStyle"
          alt="Foto upload"
          draggable="false"
          @load="onUserImageLoad"
        />
      </div>

      <svg
        v-if="!viewerMode && !loading && !loadError"
        class="guide-overlay"
        :viewBox="`0 0 ${stageWidth} ${stageHeight}`"
        preserveAspectRatio="none"
      >
        <g v-for="guide in layoutGuides" :key="guide.key">
          <rect
            :x="guide.x"
            :y="guide.y"
            :width="guide.w"
            :height="guide.h"
            :stroke="guide.color"
            :fill="guide.fill"
            :fill-opacity="GUIDE_FILL_ALPHA"
            :stroke-opacity="GUIDE_STROKE_ALPHA"
            stroke-width="1.5"
            :stroke-dasharray="guide.dashed ? '8 4' : '0'"
            rx="2"
          />
          <text
            :x="guide.x + 6"
            :y="Math.max(guide.y + 14, 14)"
            class="guide-label"
            :fill="guide.color"
            :opacity="0.85"
          >
            {{ guide.label }}
          </text>
        </g>
      </svg>

      <div v-if="!viewerMode" class="crop-frame" />

      <div v-if="loading" class="aligner-loading">
        <v-progress-circular indeterminate color="primary" />
        <span class="text-caption mt-2">Memuat gambar...</span>
      </div>

      <v-alert v-else-if="loadError" type="error" density="compact" class="aligner-error">
        {{ loadError }}
      </v-alert>
    </div>
    </div>

    <div class="d-flex flex-wrap ga-2 mt-3 align-center">
      <v-btn
        v-if="!viewerMode"
        color="primary"
        size="small"
        variant="tonal"
        prepend-icon="mdi-auto-fix"
        :loading="autoMatching"
        :disabled="loading || !!loadError"
        @click="autoMatch"
      >
        Auto Match
      </v-btn>
      <v-btn size="small" variant="tonal" prepend-icon="mdi-magnify-plus" @click="applyZoomFactor(ZOOM_STEP_IN)">Zoom In</v-btn>
      <v-btn size="small" variant="tonal" prepend-icon="mdi-magnify-minus" @click="applyZoomFactor(ZOOM_STEP_OUT)">Zoom Out</v-btn>
      <v-btn size="small" variant="tonal" prepend-icon="mdi-rotate-left" @click="rotateBy(-ROTATE_STEP)">Putar Kiri</v-btn>
      <v-btn size="small" variant="tonal" prepend-icon="mdi-rotate-right" @click="rotateBy(ROTATE_STEP)">Putar Kanan</v-btn>
      <v-btn size="small" variant="tonal" prepend-icon="mdi-backup-restore" @click="resetView">Reset</v-btn>
    </div>

    <p v-if="viewerMode" class="text-caption mt-2 mb-0">
      Periksa foto sumber secara manual. Geser, zoom, dan putar sama seperti saat kalibrasi
      (HP: pinch 2 jari = zoom &amp; putar).
    </p>

    <v-card v-if="!viewerMode" variant="outlined" class="aligner-guide mt-3">
      <v-card-title class="text-subtitle-2 py-2">Cara memakai</v-card-title>
      <v-card-text class="pt-0">
        <p class="text-caption mb-2">
          Cocokkan foto KK dengan <strong>garis tepi dokumen</strong> (hijau putus-putus di pinggir)
          dan <strong>3 kotak panduan</strong> berwarna di dalamnya.
        </p>

        <div class="guide-legend mb-3">
          <div v-for="item in guideLegend" :key="item.label" class="guide-legend-item text-caption">
            <span class="guide-swatch" :style="{ borderColor: item.color, background: `${item.color}18` }" />
            {{ item.label }}
          </div>
        </div>

        <ol class="guide-steps text-caption mb-3">
          <li>
            Klik <strong>Auto Match</strong> agar foto diselaraskan otomatis.
            Jika belum pas, sesuaikan manual dengan tombol atau gesture di bawah.
          </li>
          <li>
            Pastikan <strong>tepi lembar KK</strong> sejajar dengan garis hijau pinggir.
            Judul &ldquo;KARTU KELUARGA&rdquo; berada di atas kotak 1 — tidak perlu masuk kotak.
          </li>
          <li>
            Geser foto agar <strong>No. KK, Nama, dan Alamat</strong> masuk kotak hijau (1),
            tabel anggota masuk kotak oranye (2), tabel hubungan masuk kotak merah muda (3).
          </li>
          <li>
            Setelah pas, klik <strong>{{ confirmLabel }}</strong> di bawah dialog untuk melanjutkan OCR.
          </li>
        </ol>

        <v-divider class="mb-2" />

        <div class="text-caption">
          <div class="font-weight-medium mb-1">Kontrol manual</div>
          <div class="d-flex flex-wrap ga-x-4 ga-y-1">
            <span><strong>HP:</strong> 1 jari = geser &nbsp;|&nbsp; pinch 2 jari = zoom &amp; putar</span>
            <span><strong>Komputer:</strong> klik-tahan = geser &nbsp;|&nbsp; scroll = zoom</span>
            <span><strong>Reset</strong> = kembalikan posisi awal</span>
          </div>
        </div>
      </v-card-text>
    </v-card>

    <v-alert
      v-if="!viewerMode && autoMatchMsg"
      :type="autoMatchMsg.includes('gagal') ? 'warning' : 'success'"
      density="compact"
      class="mt-2"
    >
      {{ autoMatchMsg }}
    </v-alert>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import api from '@/api'

const props = defineProps({
  file: { type: [File, Blob, Array], default: null },
  aspectRatio: { type: Number, default: 1.414 },
  regions: { type: Object, default: () => ({}) },
  confirmLabel: { type: String, default: 'Konfirmasi & Upload' },
  viewerMode: { type: Boolean, default: false },
})

// 3 kotak panduan selaraskan — tidak saling tumpang tindih
const GUIDE_DEFS = [
  { key: 'header_block', label: '1. Identitas (No. KK, Nama, Alamat)', color: '#00897B', dashed: false },
  { key: 'members_table', label: '2. Tabel Data Anggota', color: '#FB8C00', dashed: true },
  { key: 'hubungan_table', label: '3. Tabel Hubungan & Status', color: '#D81B60', dashed: true },
]

const guideLegend = [
  { label: 'Garis pinggir = tepi lembar KK', color: '#00897B' },
  ...GUIDE_DEFS.map((g) => ({ label: g.label, color: g.color })),
]

const ALIGN_GUIDE_REGIONS = {
  header_block: { x: 0.02, y: 0.05, w: 0.96, h: 0.135 },
  members_table: { x: 0.015, y: 0.19, w: 0.97, h: 0.255 },
  hubungan_table: { x: 0.015, y: 0.445, w: 0.97, h: 0.525 },
}

// Overlay tipis agar foto tetap terlihat jelas
const GUIDE_FILL_ALPHA = 0.035
const GUIDE_STROKE_ALPHA = 0.38

const outerEl = ref(null)
const containerEl = ref(null)
const userImgEl = ref(null)
const userPreviewUrl = ref('')
const userImage = ref(null)
const stageWidth = ref(640)
const stageHeight = ref(465)
const scale = ref(1)
const fitScale = ref(1)
const rotation = ref(0)
const offsetX = ref(0)
const offsetY = ref(0)
const dragging = ref(false)
const pinching = ref(false)
const lastX = ref(0)
const lastY = ref(0)
const loading = ref(true)
const loadError = ref('')
const autoMatching = ref(false)
const autoMatchMsg = ref('')
let resizeObserver = null
let userObjectUrl = ''
let workingBlob = null
let pinchStartDistance = 0
let pinchStartScale = 1
let lastPinchDistance = 0
let lastPinchAngle = 0

// Zoom halus — perubahan kecil per langkah
const ZOOM_STEP = 1.012
const ZOOM_STEP_IN = ZOOM_STEP
const ZOOM_STEP_OUT = 1 / ZOOM_STEP
const ROTATE_STEP = 1.5
const WHEEL_ZOOM_SENSITIVITY = 0.00075
const PINCH_SENSITIVITY = 0.32
const PINCH_MAX_FRAME_RATIO = 1.006
const PINCH_MIN_FRAME_RATIO = 1 / PINCH_MAX_FRAME_RATIO

const docAspectRatio = computed(() => props.aspectRatio || 1.3753)

const stageStyle = computed(() => ({
  width: `${stageWidth.value}px`,
  height: `${stageHeight.value}px`,
}))

const userPhotoStyle = computed(() => ({
  transform: `translate(${offsetX.value}px, ${offsetY.value}px) rotate(${rotation.value}deg) scale(${scale.value})`,
  transformOrigin: '0 0',
}))

const layoutGuides = computed(() => {
  const w = stageWidth.value
  const h = stageHeight.value
  return GUIDE_DEFS.map((def) => {
    const rect = ALIGN_GUIDE_REGIONS[def.key]
    if (!rect?.w) return null
    return {
      key: def.key,
      label: def.label,
      color: def.color,
      dashed: def.dashed,
      fill: def.color,
      x: rect.x * w,
      y: rect.y * h,
      w: rect.w * w,
      h: rect.h * h,
    }
  }).filter(Boolean)
})

function resolveFile(input) {
  if (!input) return null
  if (Array.isArray(input)) return input[0] || null
  return input
}

function revokeUserPreview() {
  if (userObjectUrl) {
    URL.revokeObjectURL(userObjectUrl)
    userObjectUrl = ''
  }
  userPreviewUrl.value = ''
}

async function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = () => reject(new Error('Gagal membaca file'))
    reader.readAsDataURL(blob)
  })
}

async function loadImageElement(src) {
  const img = new Image()
  await new Promise((resolve, reject) => {
    img.onload = () => resolve()
    img.onerror = () => reject(new Error('Gagal memuat gambar'))
    img.src = src
  })
  return img
}

async function loadUserImage() {
  loading.value = true
  loadError.value = ''
  autoMatchMsg.value = ''
  workingBlob = null
  revokeUserPreview()
  userImage.value = null

  const blob = resolveFile(props.file)
  if (!blob) {
    loading.value = false
    loadError.value = 'File foto tidak ditemukan'
    return
  }

  try {
    userObjectUrl = URL.createObjectURL(blob)
    userPreviewUrl.value = userObjectUrl
    userImage.value = await loadImageElement(userPreviewUrl.value)
  } catch {
    try {
      userPreviewUrl.value = await blobToDataUrl(blob)
      userImage.value = await loadImageElement(userPreviewUrl.value)
    } catch {
      loadError.value = 'Format foto tidak didukung browser ini. Coba JPG atau PNG.'
      userPreviewUrl.value = ''
      userImage.value = null
    }
  } finally {
    loading.value = false
    await nextTick()
    fitImageToStage()
    await refresh()
  }
}

function measureStage() {
  const ratio = docAspectRatio.value
  const containerW = outerEl.value?.clientWidth
    || containerEl.value?.parentElement?.clientWidth
    || Math.min(window.innerWidth - 48, 852)
  const maxHeight = Math.floor(window.innerHeight * (props.viewerMode ? 0.36 : 0.62))

  let width = Math.max(containerW, 240)
  let height = width / ratio

  if (height > maxHeight) {
    height = maxHeight
    width = height * ratio
  }

  if (width > containerW) {
    width = containerW
    height = width / ratio
  }

  stageWidth.value = Math.max(Math.floor(width), 240)
  stageHeight.value = Math.max(Math.floor(stageWidth.value / ratio), 1)
}

function computeFitScale() {
  const img = userImage.value
  if (!img?.naturalWidth || !stageWidth.value || !stageHeight.value) {
    return fitScale.value > 0 ? fitScale.value : 1
  }
  return Math.min(
    stageWidth.value / img.naturalWidth,
    stageHeight.value / img.naturalHeight,
  )
}

function fitImageToStage() {
  const img = userImage.value
  if (!img?.naturalWidth || !stageWidth.value || !stageHeight.value) return
  const fitted = computeFitScale()
  fitScale.value = fitted
  rotation.value = 0
  scale.value = fitted
  offsetX.value = (stageWidth.value - img.naturalWidth * fitted) / 2
  offsetY.value = (stageHeight.value - img.naturalHeight * fitted) / 2
}

function rotationRad() {
  return (rotation.value * Math.PI) / 180
}

function imagePointAtScreen(cx, cy) {
  const r = rotationRad()
  const s = scale.value
  const dx = cx - offsetX.value
  const dy = cy - offsetY.value
  const cos = Math.cos(-r)
  const sin = Math.sin(-r)
  return {
    x: (cos * dx - sin * dy) / s,
    y: (sin * dx + cos * dy) / s,
  }
}

function applyRotationDelta(cx, cy, deltaDeg) {
  if (!deltaDeg) return
  const pt = imagePointAtScreen(cx, cy)
  rotation.value += deltaDeg
  const r = rotationRad()
  const cos = Math.cos(r)
  const sin = Math.sin(r)
  const s = scale.value
  offsetX.value = cx - s * (cos * pt.x - sin * pt.y)
  offsetY.value = cy - s * (sin * pt.x + cos * pt.y)
}

function rotateBy(deg) {
  ensureViewReady()
  applyRotationDelta(stageWidth.value / 2, stageHeight.value / 2, deg)
}

function minZoomScale() {
  return Math.max(computeFitScale() * 0.35, 0.01)
}

function maxZoomScale() {
  const base = computeFitScale()
  return Math.max(base * 12, base * 2)
}

function ensureViewReady() {
  const expected = computeFitScale()
  if (!expected || !Number.isFinite(expected)) return
  fitScale.value = expected
  // Skala masih default (1) padahal foto perlu dikecilkan — fit dulu sebelum zoom
  if (scale.value >= 0.99 && expected < 0.5) {
    fitImageToStage()
  }
}

function resetView() {
  fitImageToStage()
}

function saveViewSnapshot() {
  return {
    scale: scale.value,
    rotation: rotation.value,
    offsetX: offsetX.value,
    offsetY: offsetY.value,
    previewUrl: userPreviewUrl.value,
    objectUrl: userObjectUrl,
    blob: workingBlob,
    image: userImage.value,
  }
}

function restoreViewSnapshot(snapshot) {
  if (!snapshot) return
  scale.value = snapshot.scale
  rotation.value = snapshot.rotation ?? 0
  offsetX.value = snapshot.offsetX
  offsetY.value = snapshot.offsetY
  userPreviewUrl.value = snapshot.previewUrl
  userObjectUrl = snapshot.objectUrl || ''
  workingBlob = snapshot.blob || null
  userImage.value = snapshot.image || null
}

async function applyAlignedBlob(blob) {
  if (!blob || blob.size < 500) {
    throw new Error('Respons gambar tidak valid')
  }
  if (blob.type && blob.type.includes('json')) {
    const detail = await blob.text()
    throw new Error(detail || 'Auto match gagal')
  }

  const nextUrl = URL.createObjectURL(blob)
  try {
    const img = await loadImageElement(nextUrl)
    revokeUserPreview()
    workingBlob = blob
    userObjectUrl = nextUrl
    userPreviewUrl.value = nextUrl
    userImage.value = img
    fitImageToStage()
  } catch (err) {
    URL.revokeObjectURL(nextUrl)
    throw err
  }
}

function clientSideAutoMatch() {
  const img = userImage.value
  if (!img?.naturalWidth || !stageWidth.value || !stageHeight.value) return false

  const naturalW = img.naturalWidth
  const naturalH = img.naturalHeight
  const sampleW = Math.min(naturalW, 900)
  const sampleH = Math.round(naturalH * (sampleW / naturalW))

  const canvas = document.createElement('canvas')
  canvas.width = sampleW
  canvas.height = sampleH
  const ctx = canvas.getContext('2d')
  ctx.drawImage(img, 0, 0, sampleW, sampleH)
  const { data } = ctx.getImageData(0, 0, sampleW, sampleH)

  let minX = sampleW
  let minY = sampleH
  let maxX = 0
  let maxY = 0
  const step = 3

  for (let y = 0; y < sampleH; y += step) {
    for (let x = 0; x < sampleW; x += step) {
      const i = (y * sampleW + x) * 4
      const lum = 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]
      if (lum < 242) {
        minX = Math.min(minX, x)
        minY = Math.min(minY, y)
        maxX = Math.max(maxX, x)
        maxY = Math.max(maxY, y)
      }
    }
  }

  if (maxX <= minX || maxY <= minY) {
    fitImageToStage()
    return true
  }

  const ratio = naturalW / sampleW
  const docX = minX * ratio
  const docY = minY * ratio
  const docW = (maxX - minX) * ratio
  const docH = (maxY - minY) * ratio

  const fit = Math.min(stageWidth.value / docW, stageHeight.value / docH) * 0.98
  fitScale.value = computeFitScale()
  rotation.value = 0
  scale.value = fit
  offsetX.value = -docX * fit + (stageWidth.value - docW * fit) / 2
  offsetY.value = -docY * fit + (stageHeight.value - docH * fit) / 2
  return true
}

async function autoMatch() {
  const blob = workingBlob || resolveFile(props.file)
  if (!blob || !userImage.value) return

  const snapshot = saveViewSnapshot()
  autoMatching.value = true
  autoMatchMsg.value = ''

  try {
    const fd = new FormData()
    const name = blob.name || 'photo.jpg'
    fd.append('file', blob, name)
    fd.append('aspect_ratio', String(props.aspectRatio || 1.3753))
    const { data } = await api.post('/import/auto-align', fd, { responseType: 'blob' })
    await applyAlignedBlob(data)
    autoMatchMsg.value = 'Foto berhasil diselaraskan otomatis'
  } catch (err) {
    restoreViewSnapshot(snapshot)
    const ok = clientSideAutoMatch()
    if (ok) {
      autoMatchMsg.value = 'Auto match lokal diterapkan (sesuaikan manual jika perlu)'
    } else {
      autoMatchMsg.value = 'Auto match gagal — silakan geser manual'
    }
    console.warn('Auto match error:', err?.response?.data || err?.message || err)
  } finally {
    autoMatching.value = false
  }
}

function onUserImageLoad() {
  if (userImgEl.value) userImage.value = userImgEl.value
  resetView()
}

function resizeStage() {
  const prevW = stageWidth.value
  const prevH = stageHeight.value
  measureStage()

  if (!userImage.value?.naturalWidth || !prevW || !prevH) {
    resetView()
    return
  }

  const factor = stageWidth.value / prevW
  if (Math.abs(factor - 1) < 0.001) return

  offsetX.value *= factor
  offsetY.value *= factor
  scale.value *= factor
  fitScale.value = computeFitScale()
}

function onOrientationChange() {
  requestAnimationFrame(() => {
    resizeStage()
    setTimeout(resizeStage, 120)
    setTimeout(resizeStage, 350)
  })
}

async function refresh() {
  await nextTick()
  requestAnimationFrame(() => {
    resizeStage()
    setTimeout(resizeStage, 80)
    setTimeout(resizeStage, 300)
  })
}

function onPointerDown(event) {
  if (loading.value || loadError.value) return
  dragging.value = true
  lastX.value = event.clientX
  lastY.value = event.clientY
}

function onPointerMove(event) {
  if (!dragging.value) return
  offsetX.value += event.clientX - lastX.value
  offsetY.value += event.clientY - lastY.value
  lastX.value = event.clientX
  lastY.value = event.clientY
}

function onPointerUp() {
  dragging.value = false
}

function touchDistance(touches) {
  const dx = touches[0].clientX - touches[1].clientX
  const dy = touches[0].clientY - touches[1].clientY
  return Math.hypot(dx, dy)
}

function touchCenter(touches, rect) {
  const cx = (touches[0].clientX + touches[1].clientX) / 2
  const cy = (touches[0].clientY + touches[1].clientY) / 2
  return { x: cx - rect.left, y: cy - rect.top }
}

function touchAngle(touches) {
  return Math.atan2(
    touches[1].clientY - touches[0].clientY,
    touches[1].clientX - touches[0].clientX,
  )
}

function onTouchStart(event) {
  if (loading.value || loadError.value) return

  if (event.touches.length === 2) {
    dragging.value = false
    pinching.value = true
    const rect = containerEl.value?.getBoundingClientRect()
    if (!rect) return
    pinchStartDistance = touchDistance(event.touches)
    lastPinchDistance = pinchStartDistance
    lastPinchAngle = touchAngle(event.touches)
    pinchStartScale = scale.value
    return
  }

  if (event.touches.length !== 1) return
  pinching.value = false
  dragging.value = true
  lastX.value = event.touches[0].clientX
  lastY.value = event.touches[0].clientY
}

function onTouchMove(event) {
  if (pinching.value && event.touches.length === 2) {
    const rect = containerEl.value?.getBoundingClientRect()
    if (!rect || !lastPinchDistance) return
    const dist = touchDistance(event.touches)
    const center = touchCenter(event.touches, rect)
    const angle = touchAngle(event.touches)

    let ratio = dist / lastPinchDistance
    ratio = 1 + (ratio - 1) * PINCH_SENSITIVITY
    ratio = Math.min(Math.max(ratio, PINCH_MIN_FRAME_RATIO), PINCH_MAX_FRAME_RATIO)
    setScale(scale.value * ratio, center.x, center.y)

    const deltaAngle = angle - lastPinchAngle
    if (Math.abs(deltaAngle) > 0.0005) {
      applyRotationDelta(center.x, center.y, (deltaAngle * 180) / Math.PI)
    }

    lastPinchDistance = dist
    lastPinchAngle = angle
    return
  }

  if (!dragging.value || event.touches.length !== 1) return
  offsetX.value += event.touches[0].clientX - lastX.value
  offsetY.value += event.touches[0].clientY - lastY.value
  lastX.value = event.touches[0].clientX
  lastY.value = event.touches[0].clientY
}

function onTouchEnd(event) {
  if (event.touches.length === 0) {
    dragging.value = false
    pinching.value = false
    pinchStartDistance = 0
    lastPinchDistance = 0
    lastPinchAngle = 0
    return
  }

  if (event.touches.length === 1 && pinching.value) {
    pinching.value = false
    pinchStartDistance = 0
    lastPinchDistance = 0
    lastPinchAngle = 0
    dragging.value = true
    lastX.value = event.touches[0].clientX
    lastY.value = event.touches[0].clientY
  }
}

function onWheel(event) {
  const rect = containerEl.value?.getBoundingClientRect()
  const ax = rect ? event.clientX - rect.left : stageWidth.value / 2
  const ay = rect ? event.clientY - rect.top : stageHeight.value / 2
  const factor = Math.exp(-event.deltaY * WHEEL_ZOOM_SENSITIVITY)
  setScale(scale.value * factor, ax, ay)
}

function setScale(nextScale, anchorX, anchorY) {
  ensureViewReady()
  const ax = anchorX ?? stageWidth.value / 2
  const ay = anchorY ?? stageHeight.value / 2
  const minS = minZoomScale()
  const maxS = maxZoomScale()

  let next = nextScale
  if (next > maxS) next = maxS
  if (next < minS && !(nextScale > scale.value && scale.value < minS)) {
    next = minS
  }

  if (Math.abs(next - scale.value) < 1e-6) return

  const pt = imagePointAtScreen(ax, ay)
  const r = rotationRad()
  const cos = Math.cos(r)
  const sin = Math.sin(r)
  scale.value = next
  offsetX.value = ax - next * (cos * pt.x - sin * pt.y)
  offsetY.value = ay - next * (sin * pt.x + cos * pt.y)
}

function applyZoomFactor(factor, anchorX, anchorY) {
  ensureViewReady()
  setScale(scale.value * factor, anchorX, anchorY)
}

function exportOutputSize() {
  const ratio = docAspectRatio.value
  const outW = 2338
  return { outW, outH: Math.round(outW / ratio) }
}

async function exportAligned() {
  const img = userImage.value
  if (!img?.naturalWidth) return null

  const { outW, outH } = exportOutputSize()
  const ratio = outW / stageWidth.value

  const output = document.createElement('canvas')
  output.width = outW
  output.height = outH
  const ctx = output.getContext('2d')
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, outW, outH)
  ctx.save()
  ctx.scale(ratio, ratio)
  ctx.beginPath()
  ctx.rect(0, 0, stageWidth.value, stageHeight.value)
  ctx.clip()
  ctx.translate(offsetX.value, offsetY.value)
  ctx.rotate(rotationRad())
  ctx.scale(scale.value, scale.value)
  ctx.drawImage(img, 0, 0)
  ctx.restore()

  return new Promise((resolve) => {
    output.toBlob((blob) => resolve(blob), 'image/jpeg', 0.92)
  })
}

defineExpose({ exportAligned, refresh })

watch(() => props.file, loadUserImage, { deep: true })

onMounted(async () => {
  measureStage()
  if (typeof ResizeObserver !== 'undefined' && outerEl.value) {
    resizeObserver = new ResizeObserver(() => resizeStage())
    resizeObserver.observe(outerEl.value)
  }
  window.addEventListener('resize', resizeStage)
  window.addEventListener('orientationchange', onOrientationChange)
  await loadUserImage()
  await refresh()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeStage)
  window.removeEventListener('orientationchange', onOrientationChange)
  resizeObserver?.disconnect()
  revokeUserPreview()
})
</script>

<style scoped>
.photo-aligner {
  width: 100%;
}

.aligner-stage-outer {
  width: 100%;
  display: flex;
  justify-content: center;
}

.aligner-stage {
  position: relative;
  flex-shrink: 0;
  min-width: 240px;
  min-height: 200px;
  background: #eceff1;
  border-radius: 8px;
  overflow: hidden;
  touch-action: none;
  cursor: grab;
  user-select: none;
}

.photo-layer {
  position: absolute;
  inset: 0;
  overflow: hidden;
  z-index: 1;
}

.user-photo {
  position: absolute;
  top: 0;
  left: 0;
  max-width: none;
  pointer-events: none;
}

.guide-overlay {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 2;
}

.guide-label {
  font-size: 10px;
  font-weight: 700;
  font-family: sans-serif;
  paint-order: stroke;
  stroke: rgba(255, 255, 255, 0.75);
  stroke-width: 2px;
}

.aligner-loading {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: rgba(236, 239, 241, 0.9);
}

.aligner-error {
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 5;
}

.crop-frame {
  pointer-events: none;
  position: absolute;
  inset: 0;
  border: 1.5px dashed rgba(0, 137, 123, 0.38);
  z-index: 3;
}

.aligner-guide {
  background: rgba(236, 239, 241, 0.45);
}

.guide-legend {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.guide-legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.guide-swatch {
  flex-shrink: 0;
  width: 14px;
  height: 10px;
  border: 1.5px solid;
  border-radius: 2px;
}

.guide-steps {
  margin: 0;
  padding-left: 1.1rem;
}

.guide-steps li {
  margin-bottom: 6px;
}

.guide-steps li:last-child {
  margin-bottom: 0;
}
</style>
