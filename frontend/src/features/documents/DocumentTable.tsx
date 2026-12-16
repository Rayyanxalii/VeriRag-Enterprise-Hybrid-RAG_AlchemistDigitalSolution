import type { LibraryDocument } from "../../api/types";
import { formatDate, formatSize } from "../../components/format";
import { StatusLabel } from "../../components/StatusLabel";

interface Props {
  documents: LibraryDocument[];
  onDelete: (document: LibraryDocument) => void;
}

export function DocumentTable({ documents, onDelete }: Props) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Department</th>
            <th>Status</th>
            <th className="number">Chunks</th>
            <th className="number">Pages</th>
            <th className="number">Size</th>
            <th>Uploaded</th>
            <th>
              <span className="visually-hidden">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {documents.map((document) => (
            <tr key={document.id}>
              <td className="document-name">
                {document.name}
                {document.error_message && <p className="row-note error-text">{document.error_message}</p>}
                {document.flagged_passages > 0 && (
                  <p className="row-note">
                    {document.flagged_passages} suspicious {document.flagged_passages === 1 ? "passage" : "passages"}{" "}
                    removed (possible prompt injection)
                  </p>
                )}
              </td>
              <td>{document.department}</td>
              <td>
                <StatusLabel status={document.status} />
              </td>
              <td className="number">{document.status === "ready" ? document.chunk_count : "–"}</td>
              <td className="number">{document.page_count ?? "–"}</td>
              <td className="number">{formatSize(document.size_bytes)}</td>
              <td className="nowrap">{formatDate(document.uploaded_at)}</td>
              <td>
                <button
                  type="button"
                  className="button-quiet"
                  aria-label={`Delete ${document.name}`}
                  onClick={() => onDelete(document)}
                >
                  Delete
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
