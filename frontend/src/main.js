import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import '@/styles/typography.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import { id } from 'vuetify/locale'

const savedTheme = typeof localStorage !== 'undefined'
  ? localStorage.getItem('wargakita-theme')
  : null

const fontVariables = {
  'font-body': 'Google Sans, sans-serif',
  'font-heading': 'Google Sans, sans-serif',
}

const vuetify = createVuetify({
  components,
  directives,
  locale: { locale: 'id', messages: { id } },
  theme: {
    defaultTheme: savedTheme === 'dark' ? 'dark' : 'light',
    themes: {
      light: {
        dark: false,
        colors: {
          primary: '#00897B',
          secondary: '#455A64',
          accent: '#FFB300',
          error: '#D32F2F',
          info: '#0288D1',
          success: '#2E7D32',
          warning: '#F57C00',
          background: '#F4F7F6',
          surface: '#FFFFFF',
          sidebar: '#004D40',
        },
        variables: fontVariables,
      },
      dark: {
        dark: true,
        colors: {
          primary: '#26A69A',
          secondary: '#90A4AE',
          accent: '#FFB300',
          error: '#EF5350',
          info: '#29B6F6',
          success: '#66BB6A',
          warning: '#FFA726',
          background: '#0F1412',
          surface: '#1A2421',
          sidebar: '#001A14',
        },
        variables: fontVariables,
      },
    },
  },
})

createApp(App).use(createPinia()).use(router).use(vuetify).mount('#app')
