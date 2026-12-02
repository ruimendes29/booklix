import '@fontsource-variable/inter'
import '@mdi/font/css/materialdesignicons.css'
import 'vuetify/styles'
import '../styles.css'
import { createVuetify } from 'vuetify'

// Paleta da skill UI UX Pro Max: estilo "Dark Mode (OLED)", cinema escuro + vermelho de "play".
export default createVuetify({
  // Um só raio para tudo (chips, botões, campos, avatar, cartões); nada de pills nem círculos soltos.
  // Superfícies encostadas às bordas do ecrã (header, barras) não têm raio, senão o conteúdo aparece nos cantos.
  defaults: {
    global: { rounded: 'lg' },
    VAppBar: { rounded: 0 },
    VToolbar: { rounded: 0 },
  },
  theme: {
    defaultTheme: 'dark',
    themes: {
      dark: {
        dark: true,
        colors: {
          background: '#000000',
          surface: '#0C0C0D',
          'surface-variant': '#181818',
          'on-surface-variant': '#94A3B8',
          primary: '#E11D48',
          'on-primary': '#FFFFFF',
          secondary: '#94A3B8',
          error: '#EF4444',
          'on-background': '#F8FAFC',
          'on-surface': '#F8FAFC',
        },
      },
    },
  },
})
