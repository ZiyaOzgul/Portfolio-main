import plugin from "tailwindcss/plugin";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      // Studio theme: a marigold photo backdrop, charcoal suit, warm cream light
      colors: {
        primary: "#24272B", // charcoal: page background, text on marigold
        tertiary: "#30343A", // raised surfaces on charcoal
        accent: "#F4B03A", // marigold
        "accent-light": "#FFCB62",
        "white-100": "#FFE9BF", // cream: headings and strong text on charcoal
        secondary: "#C9C2B4", // body text on charcoal
      },
      fontFamily: {
        sans: ['"Bricolage Grotesque"', "sans-serif"],
      },
      fontSize: {
        name: ["var(--name)", { lineHeight: "0.82" }],
        "name-wide": ["min(18.5vw, 44svh)", { lineHeight: "0.95" }],
        section: ["clamp(3.25rem, 9vw, 7.5rem)", { lineHeight: "0.9" }],
        statement: ["clamp(2.5rem, 5.4vw, 5rem)", { lineHeight: "0.98" }],
        project: ["clamp(2.25rem, 4.5vw, 3.75rem)", { lineHeight: "0.95" }],
      },
      boxShadow: {
        card: "0 24px 60px -20px rgb(0 0 0 / 0.45)",
      },
      screens: {
        xs: "450px",
      },
      backgroundImage: {
        backdrop:
          "radial-gradient(60% 70% at 50% 62%, theme(colors.accent-light), transparent 75%)",
      },
      transitionTimingFunction: {
        out: "cubic-bezier(0.2, 0.8, 0.2, 1)",
      },
      animation: {
        "step-left": "step-left 0.9s cubic-bezier(0.2, 0.8, 0.2, 1) both",
        "step-right": "step-right 0.9s cubic-bezier(0.2, 0.8, 0.2, 1) both",
      },
      keyframes: {
        // The two names step out from behind the character
        "step-left": { from: { transform: "translateX(60%)" } },
        "step-right": { from: { transform: "translateX(-60%)" } },
      },
    },
  },
  plugins: [
    plugin(({ addVariant }) => {
      // Inside a TiltCard: `near` = in the middle of a touch screen, `lit` = that, or under the mouse
      addVariant("near", ".tilt[data-near] &");
      addVariant("lit", ["@media (hover: hover) { .tilt:hover & }", ".tilt[data-near] &"]);
    }),
  ],
};
