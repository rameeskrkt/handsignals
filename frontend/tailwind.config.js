/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        void: "#05060b",
        obsidian: "#0a0c14",
        panel: "#0f1220",
        cyanGlow: "#22d3ee",
        violetGlow: "#8b5cf6",
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
      },
      boxShadow: {
        cyan: "0 0 24px -6px rgba(34, 211, 238, 0.35)",
        violet: "0 0 24px -6px rgba(139, 92, 246, 0.35)",
      },
    },
  },
  plugins: [],
};
