import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";
import { viteSingleFile } from "vite-plugin-singlefile";
export default defineConfig({
  plugins: [tailwindcss(), vue(), viteSingleFile()],
  build: {
    target: "safari14",
    cssTarget: ["chrome111", "safari16.4"],
    outDir: "../src/flashforgecontrol",
    emptyOutDir: false,
    rollupOptions: { output: { entryFileNames: "ignored.js" } },
  },
});
