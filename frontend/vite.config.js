import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Forward /api calls to Flask so the frontend needs no CORS setup.
    proxy: { "/api": "http://127.0.0.1:5000" },
  },
});
