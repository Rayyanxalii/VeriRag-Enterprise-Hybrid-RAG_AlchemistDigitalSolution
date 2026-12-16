import { useState, type FormEvent, type KeyboardEvent } from "react";
import type { LibraryDocument, SearchScope } from "../../api/types";

interface Props {
  documents: LibraryDocument[];
  departments: string[];
  disabled: boolean;
  onAsk: (question: string, scope: SearchScope, scopeLabel: string) => void;
}

export function Composer({ documents, departments, disabled, onAsk }: Props) {
  const [question, setQuestion] = useState("");
  const [department, setDepartment] = useState("");
  const [documentId, setDocumentId] = useState("");

  const selectable = documents.filter((document) => !department || document.department === department);
  // The chosen document may have been deleted, or may not belong to the chosen department.
  const selected = selectable.find((document) => document.id === documentId);
  const canSend = !disabled && question.trim().length >= 3;

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!canSend) return;
    const scopeLabel = selected?.name ?? (department ? `${department} documents` : "");
    onAsk(question.trim(), { documentId: selected?.id ?? "", department }, scopeLabel);
    setQuestion("");
  }

  function sendOnEnter(event: KeyboardEvent) {
    // isComposing: Enter confirms a word in Japanese or Chinese input, it does not send.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form className="composer" onSubmit={submit}>
      <div className="scope">
        <label>
          Department
          <select value={department} onChange={(event) => setDepartment(event.target.value)}>
            <option value="">All</option>
            {departments.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <label>
          Document
          <select value={selected?.id ?? ""} onChange={(event) => setDocumentId(event.target.value)}>
            <option value="">All</option>
            {selectable.map((document) => (
              <option key={document.id} value={document.id}>
                {document.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="composer-row">
        <textarea
          aria-label="Your question"
          placeholder="Ask a question about your documents"
          rows={2}
          maxLength={1000}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={sendOnEnter}
        />
        <button type="submit" className="button" disabled={!canSend}>
          Ask
        </button>
      </div>
    </form>
  );
}
