<template>
  <div>
    <v-tabs v-model="provider" density="compact" class="mb-2">
      <v-tab value="osm" prepend-icon="mdi-map">OpenStreetMap</v-tab>
      <v-tab
        value="google"
        prepend-icon="mdi-google-maps"
        :disabled="!mapsSettings.google_maps_enabled"
      >
        Google Maps
      </v-tab>
    </v-tabs>

    <v-btn
      size="small"
      variant="tonal"
      color="primary"
      prepend-icon="mdi-crosshairs-gps"
      class="mb-2"
      :loading="locating"
      @click="useMyLocation"
    >
      Lokasi Saya
    </v-btn>

    <v-alert v-if="locError" type="warning" density="compact" class="mb-2">{{ locError }}</v-alert>
    <v-alert v-if="!hasCoords" type="info" density="compact" class="mb-2">
      Klik peta untuk menandai lokasi, atau gunakan tombol Lokasi Saya.
    </v-alert>

    <v-window v-model="provider">
      <v-window-item value="osm">
        <div ref="osmMapEl" class="map-surface" :style="{ height }" />
      </v-window-item>
      <v-window-item value="google">
        <div v-if="mapsSettings.google_maps_enabled" ref="googleMapEl" class="map-surface" :style="{ height }" />
        <v-alert v-else type="info" density="compact">
          Google Maps belum aktif. Admin perlu mengisi API key di Pengaturan.
        </v-alert>
      </v-window-item>
    </v-window>

    <p v-if="hasCoords" class="text-caption mt-2">
      Koordinat: {{ latitude?.toFixed(6) }}, {{ longitude?.toFixed(6) }}
    </p>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import L from '@/utils/leafletIcons'
import 'leaflet/dist/leaflet.css'
import { loadGoogleMaps } from '@/utils/googleMaps'
import api from '@/api'

const DEFAULT_LAT = -6.2
const DEFAULT_LNG = 106.8

const props = defineProps({
  latitude: { type: Number, default: null },
  longitude: { type: Number, default: null },
  height: { type: String, default: '300px' },
})

const emit = defineEmits(['update:latitude', 'update:longitude'])

const provider = ref('osm')
const mapsSettings = ref({ google_maps_enabled: false, api_key: '' })
const osmMapEl = ref(null)
const googleMapEl = ref(null)
const locating = ref(false)
const locError = ref('')

let osmMap
let osmMarker
let googleMap
let googleMarker

const hasCoords = computed(
  () => props.latitude != null && props.longitude != null && !Number.isNaN(props.latitude) && !Number.isNaN(props.longitude),
)

onMounted(async () => {
  try {
    const { data } = await api.get('/settings/maps')
    mapsSettings.value = data
  } catch {
    mapsSettings.value = { google_maps_enabled: false }
  }
  await nextTick()
  initOsmMap()
})

onBeforeUnmount(() => {
  osmMap?.remove()
  osmMap = null
  googleMap = null
  googleMarker = null
})

watch(provider, async (value) => {
  await nextTick()
  if (value === 'osm') {
    if (!osmMap) initOsmMap()
    else setTimeout(() => osmMap.invalidateSize(), 100)
  } else if (value === 'google' && mapsSettings.value.google_maps_enabled) {
    await initGoogleMap()
  }
})

watch(
  () => [props.latitude, props.longitude],
  ([lat, lng]) => {
    if (lat == null || lng == null) {
      osmMarker?.remove()
      osmMarker = null
      if (googleMarker) {
        googleMarker.setMap(null)
        googleMarker = null
      }
      return
    }
    syncMarker(lat, lng)
  },
)

function emitCoords(lat, lng) {
  emit('update:latitude', lat)
  emit('update:longitude', lng)
}

function mapCenter() {
  return {
    lat: hasCoords.value ? props.latitude : DEFAULT_LAT,
    lng: hasCoords.value ? props.longitude : DEFAULT_LNG,
  }
}

function ensureOsmMarker(lat, lng) {
  if (!osmMap) return
  if (!osmMarker) {
    osmMarker = L.marker([lat, lng], { draggable: true }).addTo(osmMap)
    osmMarker.on('dragend', () => {
      const p = osmMarker.getLatLng()
      emitCoords(p.lat, p.lng)
    })
  } else {
    osmMarker.setLatLng([lat, lng])
  }
}

function ensureGoogleMarker(lat, lng) {
  if (!googleMap) return
  if (!googleMarker) {
    googleMarker = new google.maps.Marker({
      position: { lat, lng },
      map: googleMap,
      draggable: true,
    })
    googleMarker.addListener('dragend', () => {
      const p = googleMarker.getPosition()
      emitCoords(p.lat(), p.lng())
    })
  } else {
    googleMarker.setPosition({ lat, lng })
  }
}

function syncMarker(lat, lng) {
  ensureOsmMarker(lat, lng)
  if (osmMap && !osmMap.getBounds().contains([lat, lng])) {
    osmMap.panTo([lat, lng])
  }
  ensureGoogleMarker(lat, lng)
  if (googleMap) googleMap.panTo({ lat, lng })
}

function initOsmMap() {
  if (!osmMapEl.value || osmMap) return
  const { lat, lng } = mapCenter()
  osmMap = L.map(osmMapEl.value).setView([lat, lng], hasCoords.value ? 15 : 11)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap',
  }).addTo(osmMap)
  if (hasCoords.value) ensureOsmMarker(lat, lng)
  osmMap.on('click', (e) => {
    ensureOsmMarker(e.latlng.lat, e.latlng.lng)
    emitCoords(e.latlng.lat, e.latlng.lng)
  })
}

async function initGoogleMap() {
  if (!googleMapEl.value || googleMap) {
    if (googleMap) setTimeout(() => google.maps.event.trigger(googleMap, 'resize'), 100)
    return
  }
  const maps = await loadGoogleMaps(mapsSettings.value.api_key)
  const { lat, lng } = mapCenter()
  googleMap = new maps.Map(googleMapEl.value, {
    center: { lat, lng },
    zoom: hasCoords.value ? 15 : 11,
    mapTypeControl: true,
    streetViewControl: false,
  })
  if (hasCoords.value) ensureGoogleMarker(lat, lng)
  googleMap.addListener('click', (e) => {
    ensureGoogleMarker(e.latLng.lat(), e.latLng.lng())
    emitCoords(e.latLng.lat(), e.latLng.lng())
  })
}

function useMyLocation() {
  if (!navigator.geolocation) {
    locError.value = 'Browser tidak mendukung geolokasi'
    return
  }
  locating.value = true
  locError.value = ''
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      const lat = pos.coords.latitude
      const lng = pos.coords.longitude
      emitCoords(lat, lng)
      syncMarker(lat, lng)
      if (osmMap) osmMap.setView([lat, lng], 16)
      if (googleMap) {
        googleMap.setCenter({ lat, lng })
        googleMap.setZoom(16)
      }
      locating.value = false
    },
    (err) => {
      locating.value = false
      locError.value = err.message || 'Gagal mengambil lokasi. Izinkan akses lokasi di browser.'
    },
    { enableHighAccuracy: true, timeout: 15000 },
  )
}
</script>

<style scoped>
.map-surface {
  width: 100%;
  border-radius: 8px;
  z-index: 0;
}
</style>
