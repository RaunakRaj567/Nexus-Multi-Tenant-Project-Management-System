import { PALETTES, type PaletteId, useThemeStore } from '../../store/themeStore'

const PALETTE_LIST = Object.values(PALETTES)

export function PaletteSwitcher() {
  const { palette, setPalette } = useThemeStore()

  return (
    <div
      className="inline-flex items-center gap-1.5 rounded-full border-2 border-[#111315] bg-white px-2.5 py-1 shadow-[2px_2px_0px_0px_#111315]"
      role="group"
      aria-label="Color palette"
    >
      {PALETTE_LIST.map((item) => {
        const active = palette === item.id
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => setPalette(item.id as PaletteId)}
            title={item.label}
            aria-label={`Switch to ${item.label} palette`}
            aria-pressed={active}
            className={`h-4 w-4 rounded-full border-2 transition-transform ${
              active
                ? 'scale-115 border-[#111315] ring-2 ring-[#111315]/25'
                : 'border-[#111315]/40 hover:scale-110 hover:border-[#111315]'
            }`}
            style={{ backgroundColor: item.accent }}
          />
        )
      })}
    </div>
  )
}
