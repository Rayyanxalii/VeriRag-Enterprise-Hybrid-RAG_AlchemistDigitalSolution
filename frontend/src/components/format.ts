export function formatDuration(milliseconds: number): string {
  return milliseconds < 1000 ? `${milliseconds} ms` : `${(milliseconds / 1000).toFixed(1)} s`;
}

export function formatNumber(value: number): string {
  return value.toLocaleString("en-US");
}

export function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** Scores run from 0 to 1. Tiny values are shown as "<0.001" instead of a misleading "0.000". */
export function formatScore(value: number): string {
  return value > 0 && value < 0.001 ? "<0.001" : value.toFixed(3);
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

const REASONS: Record<string, string> = {
  low_relevance: "No passage was relevant enough, so the language model was not asked.",
  not_in_sources: "Related passages were found, but none of them contains the answer.",
  failed_verification: "A draft answer was written, but its claims could not be proven by the sources.",
  no_documents: "There are no indexed documents in this search scope.",
};

export function explainReason(reason: string): string {
  return REASONS[reason] ?? "";
}
