import { afterEach, describe, expect, it } from 'vitest';
import { readSnapshot, SNAPSHOT_KEY, transact } from './storage.js';

const savedWindow = globalThis.window;
const savedNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
function setup(initial = {}, lock = true) {
  const values = new Map(Object.entries(initial));
  globalThis.window = { localStorage: {
    getItem: (key) => values.has(key) ? values.get(key) : null,
    setItem: (key, value) => values.set(key, String(value)),
  } };
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: lock ? { locks: {
    request: async (_name, _options, callback) => callback(),
  } } : {} });
  return values;
}
afterEach(() => {
  globalThis.window = savedWindow;
  if (savedNavigator) Object.defineProperty(globalThis, 'navigator', savedNavigator);
  else delete globalThis.navigator;
});

describe('versioned storage', () => {
  it('migrates only on successful write and preserves legacy and extra record fields', async () => {
    const values = setup({ carHistory: JSON.stringify([{ id: 1, date: 'x', kmTotal: 10, tripKm: 10, liters: 1, custom: 'preserve' }]), currentKm: '10', carMaintenance: '{}' });
    expect(readSnapshot().currentKm).toBe(10);
    expect(values.has(SNAPSHOT_KEY)).toBe(false);
    const saved = await transact((current) => ({ ...current, currentKm: 11 }));
    expect(saved.revision).toBe(1);
    expect(saved.history[0].custom).toBe('preserve');
    expect(values.has(SNAPSHOT_KEY)).toBe(true);
    for (const key of ['carHistory', 'currentKm', 'carMaintenance']) expect(values.has(key)).toBe(true);
  });
  it('fails closed when a legacy key changes after snapshot creation', async () => {
    const values = setup({ currentKm: '10' });
    await transact((current) => ({ ...current, currentKm: 11 }));
    values.set('currentKm', '12');
    expect(readSnapshot().error?.code).toBe('LEGACY_CHANGED');
    await expect(transact((current) => current)).rejects.toMatchObject({ code: 'LEGACY_CHANGED' });
    expect(values.get('currentKm')).toBe('12');
  });
  it.each(['', '   ', 'null', 'true'])('rejects malformed legacy km %j', (km) => {
    setup({ currentKm: km });
    expect(readSnapshot().error).toBeTruthy();
  });
  it('rejects null and boolean values in legacy records and maintenance', () => {
    setup({ carHistory: JSON.stringify([{ id: 1, kmTotal: null, tripKm: 10, liters: 1 }]) });
    expect(readSnapshot().error).toBeTruthy();
    setup({ carMaintenance: JSON.stringify({ oil: false }) });
    expect(readSnapshot().error).toBeTruthy();
  });
  it('reads without locks but refuses writes', async () => {
    setup({ currentKm: '3' }, false);
    expect(readSnapshot().currentKm).toBe(3);
    await expect(transact((current) => current)).rejects.toThrow(/indisponível/);
  });
  it('fails closed on a corrupt snapshot without falling back to legacy', async () => {
    setup({ [SNAPSHOT_KEY]: '{broken', currentKm: '1' });
    expect(readSnapshot().error).toBeTruthy();
    await expect(transact((current) => current)).rejects.toThrow();
  });
});
