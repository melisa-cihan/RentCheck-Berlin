import type { Config } from "tailwindcss";

// Colours are CSS variables (app/globals.css) so light and dark mode are defined once.
const token = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

const config: Config = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: token("bg"),
        surface: token("surface"),
        subtle: token("subtle"),
        border: token("border"),
        ink: token("ink"),
        muted: token("muted"),
        accent: token("accent"),
        over: token("over"),
        unclear: token("unclear"),
        ok: token("ok"),
      },
      fontFamily: { sans: ["var(--font-sans)", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};

export default config;
