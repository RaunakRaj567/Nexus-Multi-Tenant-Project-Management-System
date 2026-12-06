import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export type PaletteId = 'lime' | 'rose' | 'gold' | 'blue' | 'orange' | 'cyan' | 'red'

export interface PaletteConfig {
  id: PaletteId
  label: string
  canvas: string
  surface: string
  lane: string
  borderSoft: string
  accent: string
  accentDeep: string
}

export const PALETTES: Record<PaletteId, PaletteConfig> = {
  lime: {
    id: 'lime',
    label: 'Lime',
    canvas: '#D6EAAD',
    surface: '#E3F1C5',
    lane: '#C5E092',
    borderSoft: '#AED270',
    accent: '#84E119',
    accentDeep: '#65B808',
  },
  rose: {
    id: 'rose',
    label: 'Rose Pink',
    canvas: '#F4CEDC',
    surface: '#F8DCE6',
    lane: '#EEB6CA',
    borderSoft: '#E394B1',
    accent: '#F04E86',
    accentDeep: '#C92961',
  },
  gold: {
    id: 'gold',
    label: 'Gold Yellow',
    canvas: '#F6E5AD',
    surface: '#F9ECC2',
    lane: '#F1D67A',
    borderSoft: '#E4BE4E',
    accent: '#E5B50B',
    accentDeep: '#B88203',
  },
  blue: {
    id: 'blue',
    label: 'Blue',
    canvas: '#C8DCF9',
    surface: '#D8E7FB',
    lane: '#AFCBF4',
    borderSoft: '#86B0EC',
    accent: '#4288F0',
    accentDeep: '#1B4FD0',
  },
  orange: {
    id: 'orange',
    label: 'Orange',
    canvas: '#F7D1BA',
    surface: '#FADECE',
    lane: '#F1B897',
    borderSoft: '#E6996E',
    accent: '#ED7324',
    accentDeep: '#C44D00',
  },
  cyan: {
    id: 'cyan',
    label: 'Cyan',
    canvas: '#C2ECF3',
    surface: '#D4F2F7',
    lane: '#A2DFEA',
    borderSoft: '#73CCDC',
    accent: '#12C5D6',
    accentDeep: '#008B99',
  },
  red: {
    id: 'red',
    label: 'Red',
    canvas: '#F5C9C9',
    surface: '#F9DADA',
    lane: '#EEAEAE',
    borderSoft: '#E28989',
    accent: '#EF4444',
    accentDeep: '#C52222',
  },
}

export function applyPaletteToDocument(paletteId: PaletteId): void {
  if (typeof document === 'undefined') return
  const p = PALETTES[paletteId] || PALETTES.lime
  const root = document.documentElement
  root.style.setProperty('--bg-canvas', p.canvas)
  root.style.setProperty('--bg-surface', p.surface)
  root.style.setProperty('--bg-lane', p.lane)
  root.style.setProperty('--border-soft', p.borderSoft)
  root.style.setProperty('--accent', p.accent)
  root.style.setProperty('--accent-deep', p.accentDeep)
}

interface ThemeState {
  palette: PaletteId
  setPalette: (palette: PaletteId) => void
}

export const useThemeStore = create<ThemeState>()(
  persist(
    (set) => ({
      palette: 'lime',
      setPalette: (palette) => {
        applyPaletteToDocument(palette)
        set({ palette })
      },
    }),
    {
      name: 'nexus-theme-palette',
      onRehydrateStorage: () => (state) => {
        if (state?.palette) {
          applyPaletteToDocument(state.palette)
        }
      },
    },
  ),
)
