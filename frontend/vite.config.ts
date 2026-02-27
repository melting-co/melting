import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'path';

// Backend port: use VITE_API_PORT env var if set, otherwise default to 8000
const apiPort = process.env.VITE_API_PORT || '8000';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  build: {
    outDir: 'build',
  },
  server: {
    port: 5174, // Different port from V1 frontend
    proxy: {
      '/api': {
        target: `http://localhost:${apiPort}`,
        changeOrigin: true,
        configure: (proxy) => {
          // Fix cookie handling when proxying: ensure Set-Cookie works for localhost:5174
          // Backend may set cookies for the proxy target (localhost:8000); we need them
          // to apply to the dev server origin (localhost:5174) so they're sent on subsequent requests
          proxy.on('proxyRes', (proxyRes, req, res) => {
            const cookies = proxyRes.headers['set-cookie'];
            if (cookies) {
              proxyRes.headers['set-cookie'] = cookies.map((cookie: string) =>
                cookie
                  .replace(/;\s*Secure/gi, '') // Strip Secure in dev (localhost is HTTP)
                  .replace(/;\s*Domain=[^;]+/gi, '') // Remove Domain so browser uses request host (localhost:5174)
                  .replace(/;\s*Path=\/api[^;]*/gi, '; Path=/') // Ensure Path=/ for all API routes
              );
            }
          });
        },
      },
    },
  },
});
