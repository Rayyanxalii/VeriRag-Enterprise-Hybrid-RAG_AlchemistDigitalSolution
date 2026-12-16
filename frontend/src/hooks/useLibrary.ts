import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { AppConfig, LibraryDocument } from "../api/types";

const POLL_INTERVAL_MS = 2500;

/** Loads the server configuration and the document list, and polls while documents are being indexed. */
export function useLibrary() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [documents, setDocuments] = useState<LibraryDocument[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await api.documents());
      setError("");
    } catch (problem) {
      setError(errorMessage(problem));
    }
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [newConfig, newDocuments] = await Promise.all([api.config(), api.documents()]);
      setConfig(newConfig);
      setDocuments(newDocuments);
      setError("");
    } catch (problem) {
      setError(errorMessage(problem));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const isIndexing = documents.some((document) => document.status === "processing");
  useEffect(() => {
    if (!isIndexing) return;
    const timer = setInterval(() => void refresh(), POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [isIndexing, refresh]);

  return { config, documents, error, loading, load, refresh };
}
