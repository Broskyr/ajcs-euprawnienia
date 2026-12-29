/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          800: '#162f52',
          900: '#0f223d',
          950: '#0a182c',
        },
        psp: {
          red: '#b91c1c',
          dark: '#991b1b',
          light: '#fef2f2',
        },
      },
    },
  },
  plugins: [],
}
