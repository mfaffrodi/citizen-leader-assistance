let loadPromise = null

export function loadGoogleMaps(apiKey) {
  if (!apiKey) return Promise.reject(new Error('Google Maps API key belum dikonfigurasi'))
  if (window.google?.maps) return Promise.resolve(window.google.maps)
  if (loadPromise) return loadPromise

  loadPromise = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}`
    script.async = true
    script.defer = true
    script.onload = () => {
      if (window.google?.maps) resolve(window.google.maps)
      else reject(new Error('Google Maps gagal dimuat'))
    }
    script.onerror = () => reject(new Error('Google Maps gagal dimuat'))
    document.head.appendChild(script)
  })

  return loadPromise
}
