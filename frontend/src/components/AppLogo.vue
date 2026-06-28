<template>
  <v-img
    :src="src"
    :width="width"
    :height="height"
    :alt="alt"
    class="app-logo"
    contain
  />
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  size: { type: [Number, String], default: 40 },
  /** square = ikon; horizontal = wordmark di header */
  variant: { type: String, default: 'square' },
  alt: { type: String, default: 'Logo WargaKita' },
})

const src = '/logo.png'

const height = computed(() => Number(props.size))

const width = computed(() => {
  const h = height.value
  if (props.variant === 'horizontal') return Math.round(h * 3.2)
  return h
})
</script>

<style scoped>
.app-logo {
  flex-shrink: 0;
  border-radius: 8px;
}

.app-logo :deep(.v-img__img) {
  object-fit: contain !important;
  object-position: center;
}
</style>
