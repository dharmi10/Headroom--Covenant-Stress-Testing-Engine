/* The demo snapshot.
 *
 * A recorded set of real backend responses for the golden Teleflex deal. It
 * exists so the screens can be shown when the API is not running — on a
 * laptop at a demo table, or behind a firewall that cannot reach it. Nothing
 * here is computed: every figure is exactly what the engine returned on
 * 2026-12-13, so the offline screens cannot disagree with the live ones.
 *
 * The app says so on screen whenever it is reading from here, because a
 * figure the user cannot trace to a run is worth less than one they can.
 */

import snapshot from "./snapshot.json";

const recorded = snapshot as Record<string, unknown>;

/** Whether the current session fell back to the recording. */
let offline = false;

const listeners = new Set<(value: boolean) => void>();

export function isOffline(): boolean {
  return offline;
}

export function onOfflineChange(listener: (value: boolean) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function goOffline() {
  if (offline) return;
  offline = true;
  for (const listener of listeners) listener(true);
}

/** The recorded response for a path, or undefined if it was never recorded. */
export function recordedResponse<T>(path: string): T | undefined {
  // Query strings are stripped: the recording is keyed by route, and the only
  // query the screens send is the agreement character range, which has no
  // recorded answer and is meant to fail loudly rather than show a stale quote.
  const route = path.split("?")[0];
  const hit = recorded[route];
  if (hit === undefined) return undefined;
  goOffline();
  return structuredClone(hit) as T;
}
