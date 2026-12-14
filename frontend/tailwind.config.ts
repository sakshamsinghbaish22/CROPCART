import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        cc: {
          primary: '#1E5B42',
          'primary-dark': '#164632',
          secondary: '#66A878',
          accent: '#E9BE58',
          bg: '#F7F8F4',
          surface: '#FFFFFF',
          text: '#202A24',
          muted: '#6F7A72',
          border: '#E2E7DF',
          soft: '#EEF3EC',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        display: ['Manrope', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(32, 42, 36, 0.06), 0 1px 2px rgba(32, 42, 36, 0.04)',
        elevated: '0 10px 30px -10px rgba(30, 91, 66, 0.14)',
      },
      borderRadius: {
        xl: '0.875rem',
        '2xl': '1.25rem',
      },
    },
  },
  plugins: [],
} satisfies Config
