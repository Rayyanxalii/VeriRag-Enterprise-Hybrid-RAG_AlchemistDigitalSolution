const LABELS: Record<string, string> = {
  answered: "Answered",
  abstained: "Refused: not in documents",
  blocked: "Blocked",
  error: "Error",
  ready: "Ready",
  processing: "Indexing",
  failed: "Failed",
};

export function StatusLabel({ status }: { status: string }) {
  return <span className={`status status-${status}`}>{LABELS[status] ?? status}</span>;
}
