import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The build lands inside the Python package, which serves it. `npm run dev` proxies the API to a local server.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../raid_sim/web_dist", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
