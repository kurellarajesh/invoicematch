import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the browser talks only to the Vite server, which forwards API calls.
// That avoids CORS entirely and mirrors how a reverse proxy would work in production.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/import-api": {
        target: "http://127.0.0.1:8001",
        rewrite: (path) => path.replace(/^\/import-api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.js",
  },
});
