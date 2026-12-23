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
        over: token("over"),
        unclear: token("unclear"),
        ok: token("ok"),
        hue: token("hue"),
        glow: token("glow"),
        deep: token("deep"),
        shade: token("shade"),
      },
      fontFamily: { sans: ["var(--font-sans)", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};

export default config;
