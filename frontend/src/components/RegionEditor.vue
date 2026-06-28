<template>
  <div class="region-editor">
    <v-row class="mb-3">
      <v-col cols="12" md="4">
        <v-select
          v-model="activeGroup"
          :items="groupOptions"
          item-title="label"
          item-value="id"
          label="Bagian KK"
          density="compact"
        />
      </v-col>
      <v-col cols="12" md="8">
        <div class="d-flex flex-wrap ga-2">
          <v-chip
            v-for="field in currentGroupFields"
            :key="field.key"
            :color="field.key === activeField ? COLORS[field.key] || 'primary' : undefined"
            :variant="field.key === activeField ? 'flat' : 'outlined'"
            size="small"
            @click="activeField = field.key"
          >
            <span class="chip-dot" :style="{ background: COLORS[field.key] || '#9E9E9E' }" />
            {{ field.label }}
          </v-chip>
        </div>
      </v-col>
    </v-row>

    <v-row v-if="activeField === 'members_meta'" class="mb-3">
      <v-col cols="12" sm="4">
        <v-text-field
          v-model.number="localRegions.members.max_rows"
          label="Jumlah baris data anggota"
          type="number"
          min="1"
          max="20"
          density="compact"
          @update:model-value="syncMembersTable"
        />
      </v-col>
    </v-row>

    <div ref="wrapEl" class="editor-wrap">
      <img ref="imgEl" :src="imageSrc" class="editor-image" @load="redraw" />
      <canvas
        ref="canvasEl"
        class="editor-canvas"
        @mousedown="startDraw"
        @mousemove="drawing"
        @mouseup="endDraw"
        @mouseleave="endDraw"
        @touchstart.prevent="touchStart"
        @touchmove.prevent="touchMove"
        @touchend.prevent="endDraw"
      />
    </div>

    <v-row class="mt-3">
      <v-col v-for="legend in legendItems" :key="legend.key" cols="6" sm="4" md="3">
        <div class="legend-item">
          <span class="legend-swatch" :style="{ background: legend.color }" />
          <span class="text-caption">{{ legend.label }}</span>
        </div>
      </v-col>
    </v-row>

    <p class="text-caption mt-2">
      Pilih area di atas, lalu <strong>klik-tahan dan tarik</strong> pada gambar untuk menggambar kotak.
      Area tabel anggota menentukan seluruh blok data; kolom di dalamnya menyambung ke baris-baris di bawahnya.
    </p>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  imageSrc: { type: String, required: true },
  regions: { type: Object, required: true },
})

const emit = defineEmits(['update:regions'])

const FIELD_GROUPS = [
  {
    id: 'identitas',
    label: 'Identitas Keluarga',
    fields: [
      { key: 'no_kk', label: 'No. KK' },
      { key: 'nama_kepala_keluarga', label: 'Nama Kepala Keluarga' },
    ],
  },
  {
    id: 'alamat',
    label: 'Alamat & Wilayah',
    fields: [
      { key: 'alamat', label: 'Alamat Jalan' },
      { key: 'rt_rw', label: 'RT / RW' },
      { key: 'kelurahan', label: 'Kelurahan/Desa' },
      { key: 'kecamatan', label: 'Kecamatan' },
      { key: 'kabupaten', label: 'Kabupaten/Kota' },
      { key: 'provinsi', label: 'Provinsi' },
      { key: 'kode_pos', label: 'Kode Pos' },
    ],
  },
  {
    id: 'anggota',
    label: 'Tabel Anggota Keluarga',
    fields: [
      { key: 'members_table', label: 'Blok Tabel (keseluruhan)' },
      { key: 'members.nama', label: 'Kolom Nama' },
      { key: 'members.nik', label: 'Kolom NIK' },
      { key: 'members.jenis_kelamin', label: 'Kolom L/P' },
      { key: 'members.tempat_lahir', label: 'Kolom Tempat Lahir' },
      { key: 'members.tanggal_lahir', label: 'Kolom Tgl Lahir' },
      { key: 'members.agama', label: 'Kolom Agama' },
      { key: 'members.pekerjaan', label: 'Kolom Pekerjaan' },
      { key: 'members.hubungan', label: 'Kolom Hubungan' },
      { key: 'members_meta', label: 'Jumlah baris' },
    ],
  },
]

const COLORS = {
  no_kk: '#00897B',
  nama_kepala_keluarga: '#00695C',
  alamat: '#1E88E5',
  rt_rw: '#42A5F5',
  kelurahan: '#5C6BC0',
  kecamatan: '#7E57C2',
  kabupaten: '#AB47BC',
  provinsi: '#EC407A',
  kode_pos: '#EF5350',
  members_table: '#FB8C00',
  'members.nama': '#F57C00',
  'members.nik': '#8E24AA',
  'members.jenis_kelamin': '#5E35B1',
  'members.tempat_lahir': '#3949AB',
  'members.tanggal_lahir': '#1E88E5',
  'members.agama': '#00897B',
  'members.pekerjaan': '#43A047',
  'members.hubungan': '#D81B60',
}

const wrapEl = ref(null)
const imgEl = ref(null)
const canvasEl = ref(null)
const activeGroup = ref('identitas')
const activeField = ref('no_kk')
const localRegions = ref(ensureShape(structuredClone(props.regions)))
const drawingActive = ref(false)
const startPoint = ref(null)
const draftRect = ref(null)

const groupOptions = FIELD_GROUPS.map((g) => ({ id: g.id, label: g.label }))

const currentGroupFields = computed(() => FIELD_GROUPS.find((g) => g.id === activeGroup.value)?.fields || [])

const legendItems = computed(() => {
  const group = FIELD_GROUPS.find((g) => g.id === activeGroup.value)
  return (group?.fields || [])
    .filter((f) => f.key !== 'members_meta')
    .map((f) => ({ key: f.key, label: f.label, color: COLORS[f.key] || '#9E9E9E' }))
})

watch(activeGroup, (groupId) => {
  const group = FIELD_GROUPS.find((g) => g.id === groupId)
  if (group?.fields.length) activeField.value = group.fields[0].key
})

watch(() => props.regions, (val) => {
  localRegions.value = ensureShape(structuredClone(val))
  redraw()
}, { deep: true })

function ensureShape(regions) {
  const defaults = {
    aspect_ratio: 1.414,
    no_kk: { x: 0.55, y: 0.055, w: 0.40, h: 0.028 },
    nama_kepala_keluarga: { x: 0.28, y: 0.088, w: 0.55, h: 0.028 },
    alamat: { x: 0.12, y: 0.118, w: 0.82, h: 0.032 },
    rt_rw: { x: 0.12, y: 0.152, w: 0.25, h: 0.028 },
    kelurahan: { x: 0.38, y: 0.152, w: 0.28, h: 0.028 },
    kecamatan: { x: 0.68, y: 0.152, w: 0.28, h: 0.028 },
    kabupaten: { x: 0.12, y: 0.182, w: 0.40, h: 0.028 },
    provinsi: { x: 0.54, y: 0.182, w: 0.28, h: 0.028 },
    kode_pos: { x: 0.84, y: 0.182, w: 0.12, h: 0.028 },
    members_table: { x: 0.015, y: 0.19, w: 0.97, h: 0.255 },
    hubungan_table: { x: 0.015, y: 0.445, w: 0.97, h: 0.525 },
    members: {
      max_rows: 12,
      nama: { x: 0.06, w: 0.17 },
      nik: { x: 0.23, w: 0.14 },
      jenis_kelamin: { x: 0.37, w: 0.05 },
      tempat_lahir: { x: 0.42, w: 0.12 },
      tanggal_lahir: { x: 0.54, w: 0.08 },
      agama: { x: 0.62, w: 0.06 },
      pekerjaan: { x: 0.76, w: 0.09 },
      hubungan: { x: 0.91, w: 0.08 },
    },
  }
  const merged = { ...defaults, ...regions }
  merged.members = { ...defaults.members, ...(regions?.members || {}) }
  syncMembersTableFromTable(merged)
  return merged
}

function syncMembersTable() {
  syncMembersTableFromTable(localRegions.value)
  emitRegions()
}

function syncMembersTableFromTable(regions) {
  const table = regions.members_table
  const members = regions.members
  if (!table || !members) return
  members.start_y = table.y
  members.row_height = table.h / (members.max_rows || 12)
}

function emitRegions() {
  syncMembersTableFromTable(localRegions.value)
  emit('update:regions', structuredClone(localRegions.value))
  redraw()
}

function isHeaderField(key) {
  return !key.startsWith('members') && key !== 'members_table' && key !== 'members_meta'
}

function getRectNorm(fieldKey) {
  if (fieldKey === 'members_table') return localRegions.value.members_table
  if (isHeaderField(fieldKey)) return localRegions.value[fieldKey]
  const [, col] = fieldKey.split('.')
  const members = localRegions.value.members
  const table = localRegions.value.members_table
  const colDef = members[col]
  if (!colDef) return null
  return {
    x: colDef.x,
    y: table?.y ?? members.start_y ?? 0.2,
    w: colDef.w,
    h: members.row_height || 0.032,
  }
}

function setRectNorm(fieldKey, rect) {
  if (fieldKey === 'members_table') {
    localRegions.value.members_table = rect
    syncMembersTableFromTable(localRegions.value)
  } else if (isHeaderField(fieldKey)) {
    localRegions.value[fieldKey] = rect
  } else {
    const [, col] = fieldKey.split('.')
    localRegions.value.members[col].x = rect.x
    localRegions.value.members[col].w = rect.w
    if (localRegions.value.members_table) {
      localRegions.value.members_table.y = rect.y
      localRegions.value.members_table.h = rect.h * (localRegions.value.members.max_rows || 12)
      syncMembersTableFromTable(localRegions.value)
    } else {
      localRegions.value.members.start_y = rect.y
      localRegions.value.members.row_height = rect.h
    }
  }
  emitRegions()
}

function canvasPos(event) {
  const canvas = canvasEl.value
  const rect = canvas.getBoundingClientRect()
  const clientX = event.touches ? event.touches[0].clientX : event.clientX
  const clientY = event.touches ? event.touches[0].clientY : event.clientY
  return {
    x: (clientX - rect.left) / rect.width,
    y: (clientY - rect.top) / rect.height,
  }
}

function startDraw(event) {
  if (activeField.value === 'members_meta') return
  drawingActive.value = true
  startPoint.value = canvasPos(event)
  draftRect.value = null
}

function drawing(event) {
  if (!drawingActive.value || !startPoint.value || activeField.value === 'members_meta') return
  draftRect.value = normalizeRect(startPoint.value, canvasPos(event))
  redraw()
}

function endDraw() {
  if (!drawingActive.value || !draftRect.value || activeField.value === 'members_meta') {
    drawingActive.value = false
    return
  }
  setRectNorm(activeField.value, draftRect.value)
  drawingActive.value = false
  draftRect.value = null
}

function touchStart(event) { startDraw(event) }
function touchMove(event) { drawing(event) }

function normalizeRect(a, b) {
  return {
    x: clamp(Math.min(a.x, b.x)),
    y: clamp(Math.min(a.y, b.y)),
    w: clamp(Math.abs(b.x - a.x)),
    h: clamp(Math.abs(b.y - a.y)),
  }
}

function clamp(v) {
  return Math.max(0, Math.min(1, v))
}

function redraw() {
  const canvas = canvasEl.value
  const img = imgEl.value
  if (!canvas || !img || !img.complete) return
  canvas.width = img.clientWidth
  canvas.height = img.clientHeight
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, canvas.width, canvas.height)

  const group = FIELD_GROUPS.find((g) => g.id === activeGroup.value)
  const drawKeys = (group?.fields || [])
    .map((f) => f.key)
    .filter((k) => k !== 'members_meta')

  for (const key of drawKeys) {
    const rect = getRectNorm(key)
    if (!rect) continue
    const isTable = key === 'members_table'
    drawRect(ctx, rect, COLORS[key] || '#9E9E9E', key === activeField.value, isTable, labelFor(key))
  }

  drawMemberGrid(ctx)

  if (activeGroup.value === 'alamat' && localRegions.value.members_table) {
    drawConnector(ctx, localRegions.value.alamat, localRegions.value.members_table)
  }

  if (draftRect.value) {
    drawRect(ctx, draftRect.value, '#FFB300', true, false, 'Baru')
  }
}

function labelFor(key) {
  const field = FIELD_GROUPS.flatMap((g) => g.fields).find((f) => f.key === key)
  return field?.label || key
}

function drawConnector(ctx, topRect, bottomRect) {
  if (!topRect || !bottomRect) return
  const x = (topRect.x + topRect.w / 2) * canvasEl.value.width
  const y1 = (topRect.y + topRect.h) * canvasEl.value.height
  const y2 = bottomRect.y * canvasEl.value.height
  ctx.strokeStyle = 'rgba(30, 136, 229, 0.45)'
  ctx.lineWidth = 2
  ctx.setLineDash([6, 4])
  ctx.beginPath()
  ctx.moveTo(x, y1)
  ctx.lineTo(x, y2)
  ctx.stroke()
  ctx.setLineDash([])
}

function drawMemberGrid(ctx) {
  if (activeGroup.value !== 'anggota') return
  const members = localRegions.value.members
  const table = localRegions.value.members_table
  if (!table) return

  const maxRows = members.max_rows || 12
  const cw = canvasEl.value.width
  const ch = canvasEl.value.height

  for (let i = 1; i < maxRows; i += 1) {
    const y = (table.y + i * (table.h / maxRows)) * ch
    ctx.strokeStyle = 'rgba(251, 140, 0, 0.35)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(table.x * cw, y)
    ctx.lineTo((table.x + table.w) * cw, y)
    ctx.stroke()
  }

  const memberCols = ['members.nama', 'members.nik', 'members.jenis_kelamin', 'members.tempat_lahir', 'members.tanggal_lahir', 'members.agama', 'members.pekerjaan', 'members.hubungan']
  for (let row = 1; row < Math.min(4, maxRows); row += 1) {
    for (const key of memberCols) {
      const base = getRectNorm(key)
      if (!base) continue
      const rect = {
        x: base.x,
        y: table.y + row * (table.h / maxRows),
        w: base.w,
        h: table.h / maxRows,
      }
      drawRect(ctx, rect, COLORS[key], false, false, '', 0.12)
    }
  }
}

function hexToRgba(hex, alpha) {
  const h = hex.replace('#', '')
  const r = parseInt(h.slice(0, 2), 16)
  const g = parseInt(h.slice(2, 4), 16)
  const b = parseInt(h.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

function drawRect(ctx, rect, color, active, dashed = false, label = '', fillAlpha = 0.2) {
  const x = rect.x * canvasEl.value.width
  const y = rect.y * canvasEl.value.height
  const w = rect.w * canvasEl.value.width
  const h = rect.h * canvasEl.value.height
  ctx.strokeStyle = color
  ctx.lineWidth = active ? 3 : dashed ? 2.5 : 2
  if (dashed) ctx.setLineDash([8, 4])
  ctx.fillStyle = hexToRgba(color, fillAlpha)
  ctx.fillRect(x, y, w, h)
  ctx.strokeRect(x, y, w, h)
  if (dashed) ctx.setLineDash([])

  if (label) {
    ctx.font = 'bold 11px sans-serif'
    ctx.fillStyle = active ? color : '#263238'
    const textY = Math.max(12, y - 4)
    ctx.fillText(label, x + 4, textY < 12 ? y + 14 : textY)
  }
}

onMounted(() => {
  window.addEventListener('resize', redraw)
  redraw()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', redraw)
})
</script>

<style scoped>
.region-editor {
  width: 100%;
}

.chip-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-right: 6px;
}

.editor-wrap {
  position: relative;
  width: 100%;
  border: 1px solid rgba(0, 0, 0, 0.12);
  border-radius: 8px;
  overflow: hidden;
  background: #fafafa;
}

.editor-image {
  width: 100%;
  display: block;
}

.editor-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  touch-action: none;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.legend-swatch {
  width: 14px;
  height: 14px;
  border-radius: 3px;
  flex-shrink: 0;
}
</style>
