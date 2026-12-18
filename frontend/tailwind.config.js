/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#080808',
        surface: '#141414',
        elevated: '#1C1C20',
        border: '#303036',
        purple: {
          primary: '#854DFF',
          lavender: '#B99CFF',
        },
        text: {
          primary: '#FFFFFF',
          secondary: '#A1A1AA',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
      },
      boxShadow: {
        glow: '0 0 24px rgba(133, 77, 255, 0.18)',
        'glow-sm': '0 0 12px rgba(133, 77, 255, 0.14)',
      },
    },
  },
  plugins: [],
}
