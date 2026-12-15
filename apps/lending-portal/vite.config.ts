/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

export default defineConfig({
  // The path the app is served under, at build time; '/' by default. Must end with '/'.
  base: process.env.BASE_PATH ? `${process.env.BASE_PATH.replace(/\/+$/, '')}/` : '/',
  plugins: [react()],
  resolve: {
    // Oxygen UI pulls in the whole MUI X data grid for a component this app does
    // not use. The stub's comment explains why it is not tree-shaken. Build tables
    // from plain table elements or Oxygen primitives, never ListingTable.
    alias: [
      {
        find: /^@mui\/x-data-grid$/,
        replacement: fileURLToPath(new URL('./src/vendor/no-data-grid.ts', import.meta.url)),
      },
    ],
  },
  server: {
    host: true,
    port: Number(process.env.VITE_DEV_PORT ?? 18080),
  },
  test: {
    environment: 'jsdom',
    globals: false,
    setupFiles: ['./src/test-setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    // Oxygen UI imports prismjs files without an extension, which Node cannot resolve; let Vite process it.
    server: { deps: { inline: [/@wso2\/oxygen-ui/] } },
  },
})
