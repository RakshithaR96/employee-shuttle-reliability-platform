import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // The UI calls /api on its own origin and Vite forwards it to the
    // backend (uvicorn on :8000), so the API needs no CORS setup.
    proxy: { "/api": "http://localhost:8000" },
  },
});
