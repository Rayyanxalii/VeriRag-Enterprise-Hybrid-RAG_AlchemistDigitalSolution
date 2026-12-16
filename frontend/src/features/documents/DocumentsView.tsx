import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { LibraryDocument } from "../../api/types";
import type { useLibrary } from "../../hooks/useLibrary";
import { DocumentTable } from "./DocumentTable";
import { UploadForm } from "./UploadForm";

export function DocumentsView({ library }: { library: ReturnType<typeof useLibrary> }) {
  // Kept in memory only, so the password disappears when the page is closed.
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const { config, documents, loading, refresh } = library;

  async function deleteDocument(document: LibraryDocument) {
    if (!window.confirm(`Delete "${document.name}" and its ${document.chunk_count} chunks? This cannot be undone.`)) return;
    try {
      await api.deleteDocument(document.id, password);
      setError("");
    } catch (problem) {
      setError(errorMessage(problem));
    }
    await refresh();
  }

  return (
    <div className="page">
      <h1>Documents</h1>
      {config?.admin_password_required && (
        <label className="field admin-field">
          Admin password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <span className="muted small">Needed to upload and delete documents. Asking questions is open to everyone.</span>
        </label>
      )}
      {config && <UploadForm config={config} password={password} onUploaded={refresh} />}
      {error && (
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      )}
      {loading && <p className="muted">Loading the library…</p>}
      {!loading && documents.length === 0 && <p className="muted">The library is empty. Upload your first document above.</p>}
      {documents.length > 0 && <DocumentTable documents={documents} onDelete={deleteDocument} />}
    </div>
  );
}
