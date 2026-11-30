import { createHooks } from './cbm-augment-process.mjs';

export default {
  id: 'codebase-memory-augment',
  setup() {},
  server: async (ctx) => createHooks(ctx),
};
