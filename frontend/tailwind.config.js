/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#101B20",
        paper: "#F5F8F9",
        panel: "#FFFFFF",
        line: "#DCE4E7",
        muted: "#54666D",
        brand: {
          50: "#E9F5F7",
          100: "#CBE9EE",
          400: "#1791A3",
          500: "#0E7A8C",
          600: "#0B5F6E",
        },
        status: {
          low: "#B0762A",
          normal: "#2F7A5C",
          high: "#B03A2E",
          unknown: "#7A7A7A",
        },
      },
      fontFamily: {
        display: ["'Source Serif 4'", "Georgia", "serif"],
        body: ["'IBM Plex Sans'", "system-ui", "sans-serif"],
        mono: ["'IBM Plex Mono'", "monospace"],
      },
    },
  },
  plugins: [],
};
