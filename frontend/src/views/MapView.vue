<template>
  <v-container>
    <v-card>
      <v-card-title class="d-flex align-center flex-wrap ga-2">
        <span>Peta Lokasi KK</span>
        <v-spacer />
        <v-btn
          size="small"
          variant="tonal"
          color="primary"
          prepend-icon="mdi-crosshairs-gps"
          :loading="locating"
          @click="useMyLocation"
        >
          Lokasi Saya
        </v-btn>
      </v-card-title>
      <v-card-text>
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

        <v-alert v-if="locError" type="warning" density="compact" class="mb-2">{{ locError }}</v-alert>

        <v-window v-model="provider">
          <v-window-item value="osm">
            <div ref="osmMapEl" style="height: 500px; border-radius: 8px;" />
          </v-window-item>
          <v-window-item value="google">
            <div
              v-if="mapsSettings.google_maps_enabled"
              ref="googleMapEl"
              style="height: 500px; border-radius: 8px;"
            />
            <v-alert v-else type="info" density="compact">
              Google Maps belum aktif. Admin perlu mengisi API key di Pengaturan.
            </v-alert>
          </v-window-item>
        </v-window>
      </v-card-text>
    </v-card>
  </v-container>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import L from '@/utils/leafletIcons'
import 'leaflet/dist/leaflet.css'
import { loadGoogleMaps } from '@/utils/googleMaps'
import api from '@/api'

const provider = ref('osm')
const mapsSettings = ref({ google_maps_enabled: false, api_key: '' })
const osmMapEl = ref(null)
const googleMapEl = ref(null)
const locating = ref(false)
const locError = ref('')

let osmMap
let googleMap
const osmMarkers = []
const googleMarkers = []

onMounted(async () => {
  try {
    const [mapsRes, kkRes] = await Promise.all([
      api.get('/settings/maps'),
      api.get('/geo/kk'),
    ])
    mapsSettings.value = mapsRes.data
    await nextTick()
    initOsmMap(kkRes.data)
  } catch {
    await nextTick()
    initOsmMap([])
  }
})

onBeforeUnmount(() => {
  osmMap?.remove()
  osmMap = null
  googleMap = null
  googleMarkers.length = 0
})

watch(provider, async (value) => {
  await nextTick()
  if (value === 'osm') {
    if (!osmMap) {
      const { data } = await api.get('/geo/kk')
      initOsmMap(data)
    } else {
      setTimeout(() => osmMap.invalidateSize(), 100)
    }
  } else if (value === 'google' && mapsSettings.value.google_maps_enabled) {
    const { data } = await api.get('/geo/kk')
    await initGoogleMap(data)
  }
})

function initOsmMap(kkList) {
  if (!osmMapEl.value || osmMap) return
  osmMap = L.map(osmMapEl.value).setView([-6.2, 106.8], 13)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap',
  }).addTo(osmMap)
  addOsmMarkers(kkList)
}

function addOsmMarkers(kkList) {
  const bounds = []
  kkList.forEach((kk) => {
    if (kk.lat && kk.lng) {
      const marker = L.marker([kk.lat, kk.lng])
        .addTo(osmMap)
        .bindPopup(`<b>KK ${kk.no_kk}</b><br>${kk.alamat}`)
      osmMarkers.push(marker)
      bounds.push([kk.lat, kk.lng])
    }
  })
  if (bounds.length) osmMap.fitBounds(bounds, { padding: [30, 30] })
}

async function initGoogleMap(kkList) {
  if (!googleMapEl.value) return
  const maps = await loadGoogleMaps(mapsSettings.value.api_key)
  if (!googleMap) {
    googleMap = new maps.Map(googleMapEl.value, {
      center: { lat: -6.2, lng: 106.8 },
      zoom: 13,
      mapTypeControl: true,
      streetViewControl: false,
    })
    addGoogleMarkers(kkList, maps)
  } else {
    setTimeout(() => google.maps.event.trigger(googleMap, 'resize'), 100)
  }
}

function addGoogleMarkers(kkList, maps) {
  const bounds = new maps.LatLngBounds()
  let hasBounds = false
  kkList.forEach((kk) => {
    if (kk.lat && kk.lng) {
      const marker = new maps.Marker({
        position: { lat: kk.lat, lng: kk.lng },
        map: googleMap,
        title: `KK ${kk.no_kk}`,
      })
      const info = new maps.InfoWindow({
        content: `<b>KK ${kk.no_kk}</b><br>${kk.alamat}`,
      })
      marker.addListener('click', () => info.open({ anchor: marker, map: googleMap }))
      googleMarkers.push(marker)
      bounds.extend({ lat: kk.lat, lng: kk.lng })
      hasBounds = true
    }
  })
  if (hasBounds) googleMap.fitBounds(bounds, 30)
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

<style>
.leaflet-container { z-index: 0; }
</style>
