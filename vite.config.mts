import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: '/static/build/',
  plugins: [react()],
  build: {
    outDir: 'static/build',
    manifest: true,
    emptyOutDir: true,
    rollupOptions: { input: {
      overview: 'ui/overview/main.tsx',
      proposals: 'ui/proposals/main.tsx',
      documents: 'ui/documents/main.tsx',
      activities: 'ui/activities/main.tsx',
      reports: 'ui/reports/main.tsx',
      analytics: 'ui/analytics/main.tsx',
      calendar: 'ui/calendar/main.tsx',
      staff: 'ui/staff/main.tsx',
      compact: 'ui/compact/main.tsx',
    } },
  },
});
