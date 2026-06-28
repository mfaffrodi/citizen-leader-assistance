<template>
  <v-btn
    :class="{ 'theme-toggle--fixed': fixed }"
    :icon="iconOnly"
    :variant="variant"
    :color="btnColor"
    :size="size"
    :aria-label="isDark ? 'Mode terang' : 'Mode gelap'"
    @click="toggleTheme"
  >
    <v-icon>{{ isDark ? 'mdi-weather-sunny' : 'mdi-weather-night' }}</v-icon>
    <span v-if="!iconOnly" class="ml-2">{{ isDark ? 'Terang' : 'Gelap' }}</span>
  </v-btn>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useTheme } from 'vuetify'

defineProps({
  fixed: { type: Boolean, default: false },
  iconOnly: { type: Boolean, default: true },
  variant: { type: String, default: 'flat' },
  size: { type: String, default: 'small' },
  btnColor: { type: String, default: 'primary' },
})

const theme = useTheme()
const isDark = computed(() => theme.global.current.value.dark)

onMounted(() => {
  const saved = localStorage.getItem('wargakita-theme')
  if (saved === 'dark' || saved === 'light') {
    theme.change(saved)
  }
})

function toggleTheme() {
  const next = isDark.value ? 'light' : 'dark'
  theme.change(next)
  localStorage.setItem('wargakita-theme', next)
  document.querySelector('meta[name="theme-color"]')?.setAttribute(
    'content',
    next === 'dark' ? '#001A14' : '#00897B',
  )
}
</script>

<style scoped>
.theme-toggle--fixed {
  position: fixed;
  top: 12px;
  right: 12px;
  z-index: 2000;
}
</style>
