import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The repo is named <user>.github.io, so GitHub Pages serves it at the site
// root (https://nguyenphh0511.github.io/) and assets need no path prefix.
export default defineConfig(() => ({
  base: "/",
  plugins: [react()],
  define: {
    // Shown in the footer as "Updated YYYY-MM-DD"; rebuilt on every push by CI.
    __BUILD_DATE__: JSON.stringify(new Date().toISOString().slice(0, 10)),
  },
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: { port: 3000 },
}));
