/** @type {import('tailwindcss').Config} */
// Palette follows the supplied design brief. Text-bearing coral uses a slightly deeper shade
// (brand.DEFAULT) because #F15B45 with white text is only ~3.4:1; the exact brief coral is kept as
// brand.bright for gradients, icons and large display type.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', "Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      colors: {
        ink: { DEFAULT: "#151D2B", 700: "#2A3446", 600: "#3F4A5E", 500: "#566176", 400: "#687386", 300: "#A3ABBA" },
        canvas: "#FFFCF8",
        line: "#E9E9EC",
        peach: "#FFF0E9",
        lavender: "#E9E8F4",
        skyblue: "#E6EFFB",
        brand: { DEFAULT: "#CF4430", dark: "#B93A27", bright: "#F15B45", soft: "#FFF0E9" },
        sev: { critical: "#B42318", high: "#B4540A", medium: "#8F6200", low: "#245E9B", ok: "#137A52" },
        tint: { critical: "#FDECEA", high: "#FDF0E3", medium: "#FBF3D9", low: "#E6EFFB", ok: "#E3F5EC" },
      },
      borderRadius: { xl: "14px", "2xl": "20px" },
      boxShadow: { card: "0 1px 2px rgba(21,29,43,0.04), 0 4px 14px rgba(21,29,43,0.04)", lift: "0 8px 28px rgba(21,29,43,0.10)" },
    },
  },
  plugins: [],
};
