/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: ["./src/**/*.{js,jsx,ts,tsx}", "./public/index.html"],
  theme: {
    extend: {
      colors: {
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        card: { DEFAULT: "hsl(var(--card))", foreground: "hsl(var(--card-foreground))" },
        popover: { DEFAULT: "hsl(var(--popover))", foreground: "hsl(var(--popover-foreground))" },
        primary: { DEFAULT: "hsl(var(--primary))", foreground: "hsl(var(--primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--secondary))", foreground: "hsl(var(--secondary-foreground))" },
        muted: { DEFAULT: "hsl(var(--muted))", foreground: "hsl(var(--muted-foreground))" },
        accent: { DEFAULT: "hsl(var(--accent))", foreground: "hsl(var(--accent-foreground))" },
        destructive: { DEFAULT: "hsl(var(--destructive))", foreground: "hsl(var(--destructive-foreground))" },
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        // Kingdom palette
        cream: "#FDFBF7",
        blush: "#FFF0F5",
        lavender: "#E6E6FA",
        gold: "#D4AF37",
        "gold-deep": "#B38728",
        "gold-light": "#FCF6BA",
        plum: "#4A0E4E",
        "plum-deep": "#360A38",
        ink: "#2D1B2E",
        "ink-soft": "#5C405E",
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
        archway: "50% 50% 16px 16px / 60% 60% 16px 16px",
      },
      fontFamily: {
        // Indian/Telugu royal palette — replaces former Cormorant Garamond + Dancing Script
        display: ['"Eczar"', '"Marcellus SC"', '"Noto Serif Telugu"', "serif"],
        sans:    ['"Outfit"', "system-ui", "sans-serif"],
        // Yatra One is a Devanagari-inspired Latin face — reads as a regal
        // Indian palace inscription rather than a Western/Christian script.
        script:  ['"Yatra One"', '"Tiro Telugu"', "serif"],
        royal:   ['"Tiro Telugu"', '"Noto Serif Telugu"', "serif"],
      },
      backgroundImage: {
        "gold-foil": "linear-gradient(135deg, #BF953F, #FCF6BA, #B38728, #FBF5B7, #AA771C)",
      },
      keyframes: {
        "accordion-down": { from: { height: "0" }, to: { height: "var(--radix-accordion-content-height)" } },
        "accordion-up": { from: { height: "var(--radix-accordion-content-height)" }, to: { height: "0" } },
        float: { "0%,100%": { transform: "translateY(0px)" }, "50%": { transform: "translateY(-12px)" } },
        shimmer: { "0%": { backgroundPosition: "-200% 0" }, "100%": { backgroundPosition: "200% 0" } },
        sparkle: { "0%,100%": { opacity: "0.2", transform: "scale(0.8)" }, "50%": { opacity: "1", transform: "scale(1.2)" } },
        "ken-burns": { "0%": { transform: "scale(1) translate(0,0)" }, "100%": { transform: "scale(1.15) translate(-2%, -1%)" } },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 3s linear infinite",
        sparkle: "sparkle 2.5s ease-in-out infinite",
        "ken-burns": "ken-burns 30s ease-in-out infinite alternate",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
