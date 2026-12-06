export const SNAPSHOT_KEY = 'carSnapshot.v1';
export const LEGACY_KEYS = ['carHistory', 'currentKm', 'carMaintenance'];
const LOCK_NAME = 'carSnapshot.v1-write';

function numberValue(value) {
  if (typeof value === 'boolean' || value === null || value === undefined) return null;
  if (typeof value === 'string' && value.trim() === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function validHistory(value) {
  return Array.isArray(value) && value.every((record) => {
    if (!record || typeof record !== 'object' || Array.isArray(record)) return false;
    const id = numberValue(record.id);
    const kmTotal = numberValue(record.kmTotal);
    const tripKm = numberValue(record.tripKm);
    const liters = numberValue(record.liters);
    return id !== null && kmTotal !== null && tripKm !== null && liters !== null
      && kmTotal >= 0 && tripKm > 0 && liters > 0;
  });
}

function validMaintenance(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.values(value).every((item) => {
      const parsed = numberValue(item);
      return parsed !== null && parsed >= 0;
    });
}

export function validateSnapshot(value) {
  if (!value || value.version !== 1 || !Number.isSafeInteger(value.revision) || value.revision < 0
    || !validHistory(value.history) || typeof value.currentKm !== 'number'
    || !Number.isFinite(value.currentKm) || value.currentKm < 0
    || !validMaintenance(value.lastMaintenance)
    || (value.legacyBaseline !== undefined && (!Array.isArray(value.legacyBaseline)
      || value.legacyBaseline.length !== LEGACY_KEYS.length
      || !value.legacyBaseline.every((raw) => raw === null || typeof raw === 'string')))) {
    throw new Error('Snapshot local inválido; gravação bloqueada');
  }
  return value;
}

function localStorageOrThrow() {
  if (typeof window === 'undefined' || !window.localStorage) {
    throw new Error('Armazenamento local indisponível neste navegador');
  }
  return window.localStorage;
}

function readLegacyRaw(s) {
  return LEGACY_KEYS.map((key) => s.getItem(key));
}

function assertLegacyUnchanged(baseline, current) {
  if (baseline.some((value, index) => value !== current[index])) {
    const error = new Error('As chaves legadas foram alteradas depois da criação do snapshot. Gravação bloqueada para preservar os dados; faça uma cópia antes de recuperar.');
    error.code = 'LEGACY_CHANGED';
    throw error;
  }
}

function parseLegacy(raw) {
  const [historyRaw, kmRaw, maintenanceRaw] = raw;
  let history = [];
  let currentKm = 0;
  let lastMaintenance = {};
  try {
    if (historyRaw !== null) history = JSON.parse(historyRaw);
    if (kmRaw !== null) {
      if (kmRaw.trim() === '') throw new Error('quilometragem vazia');
      currentKm = numberValue(kmRaw);
      if (currentKm === null) throw new Error('quilometragem inválida');
    }
    if (maintenanceRaw !== null) lastMaintenance = JSON.parse(maintenanceRaw);
  } catch {
    throw new Error('Dados locais legados inválidos (JSON, km vazio ou tipo inválido); gravação bloqueada. Os dados originais foram preservados.');
  }
  if (!validHistory(history) || !validMaintenance(lastMaintenance) || currentKm < 0) {
    throw new Error('Dados locais legados inválidos (campos nulos, booleanos ou valores inválidos); gravação bloqueada. Os dados originais foram preservados.');
  }
  return {
    version: 1,
    revision: 0,
    history: history.map((record) => {
      const tripKm = numberValue(record.tripKm);
      const liters = numberValue(record.liters);
      const average = numberValue(record.average);
      return {
        ...record,
        id: numberValue(record.id),
        date: String(record.date || ''),
        kmTotal: numberValue(record.kmTotal),
        tripKm,
        liters,
        average: average !== null && average > 0 ? average : Number((tripKm / liters).toFixed(2)),
      };
    }),
    currentKm,
    lastMaintenance: Object.fromEntries(Object.entries(lastMaintenance)
      .map(([key, value]) => [key, numberValue(value)])),
    legacyBaseline: raw,
  };
}

function readLatest(s) {
  try {
    const legacyRaw = readLegacyRaw(s);
    const raw = s.getItem(SNAPSHOT_KEY);
    if (raw !== null) {
      const snapshot = validateSnapshot(JSON.parse(raw));
      if (snapshot.legacyBaseline) assertLegacyUnchanged(snapshot.legacyBaseline, legacyRaw);
      // Older snapshots did not retain the migration baseline. Capture what is observable now;
      // subsequent transactions persist it. Earlier legacy edits cannot be reconstructed.
      return snapshot.legacyBaseline ? snapshot : { ...snapshot, legacyBaseline: legacyRaw };
    }
    return parseLegacy(legacyRaw);
  } catch (error) {
    if (!error.code) error.code = 'DATA_INVALID';
    throw error;
  }
}

export function readSnapshot() {
  try { return readLatest(localStorageOrThrow()); }
  catch (error) { return { error }; }
}

export async function transact(mutator) {
  const s = localStorageOrThrow();
  const locks = typeof navigator === 'undefined' ? null : navigator.locks;
  if (!locks?.request) throw new Error('Bloqueio de gravação indisponível neste navegador; leitura continua disponível.');
  return locks.request(LOCK_NAME, { mode: 'exclusive' }, async () => {
    const current = readLatest(s);
    const next = validateSnapshot({ ...mutator(current), version: 1, revision: current.revision + 1,
      legacyBaseline: current.legacyBaseline ?? readLegacyRaw(s) });
    const serialized = JSON.stringify(next);
    // Detect cooperative/legacy edits up to the final write boundary. localStorage has no CAS;
    // non-cooperating old tabs can still race between this check and setItem.
    assertLegacyUnchanged(next.legacyBaseline, readLegacyRaw(s));
    s.setItem(SNAPSHOT_KEY, serialized);
    if (s.getItem(SNAPSHOT_KEY) !== serialized) throw new Error('Falha ao confirmar gravação; os dados originais foram preservados.');
    assertLegacyUnchanged(next.legacyBaseline, readLegacyRaw(s));
    return next;
  });
}
