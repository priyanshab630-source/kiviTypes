/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ivory: '#FBF5EC',
        cream: '#F6EBDD',
        peach: '#F2D3BE',
        terracotta: '#B45F3F',
        clay: '#8F4B34',
        cocoa: '#3D2A1E',
        mocha: '#6F5444',
        sage: '#A9C5A0',
      },
      fontFamily: {
        display: ['Georgia', 'Cambria', 'Times New Roman', 'serif'],
        body: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        warm: '0 18px 50px -24px rgba(91, 55, 35, 0.35)',
        soft: '0 8px 28px -16px rgba(91, 55, 35, 0.28)',
      },
      borderRadius: {
        '4xl': '2rem',
      },
    },
  },
  plugins: [],
}
