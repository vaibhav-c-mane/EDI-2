import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// envDir '..' -> Vite reads the single .env file in the project root
// (only variables starting with VITE_ are exposed to the browser).
export default defineConfig({
  plugins: [react()],
  envDir: '..',
  server: { port: 5173, strictPort: true },
});
