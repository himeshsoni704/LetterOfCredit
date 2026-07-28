import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4fb",
          100: "#d5e4f5",
          500: "#1e5a8a",
          600: "#1e3a5f",
          700: "#152a45",
        },
      },
    },
  },
  plugins: [],
};

export default config;
