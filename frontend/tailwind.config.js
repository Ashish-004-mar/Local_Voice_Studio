/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        studio: {
          950: '#090b10',
          900: '#0f1219',
          850: '#151923',
          800: '#1b212f',
          700: '#283145',
          600: '#3c4864',
          500: '#5c6c8f',
          accent: '#6366f1',
          emerald: '#10b981',
          amber: '#f59e0b',
        }
      }
    },
  },
  plugins: [],
}
