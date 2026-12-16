import { useState } from "react";
import { ActivityView } from "./features/activity/ActivityView";
import { AskView } from "./features/ask/AskView";
import { DocumentsView } from "./features/documents/DocumentsView";
import { useChat } from "./hooks/useChat";
import { useLibrary } from "./hooks/useLibrary";

const VIEWS = ["Ask", "Documents", "Activity"] as const;
type View = (typeof VIEWS)[number];

export function App() {
  const [view, setView] = useState<View>("Ask");
  const library = useLibrary();
  const chat = useChat(); // Lives here, so the conversation survives switching between views.

  return (
    <div className="app">
      <header className="app-header">
        <span className="brand">
          Veri<mark>Rag</mark>
        </span>
        <nav aria-label="Main">
          {VIEWS.map((name) => (
            <button
              key={name}
              type="button"
              className="nav-item"
              aria-current={view === name ? "page" : undefined}
              onClick={() => setView(name)}
            >
              {name}
            </button>
          ))}
        </nav>
      </header>

      {library.error && (
        <div className="banner" role="alert">
          <span>{library.error}</span>
          <button type="button" className="button-quiet" onClick={() => void library.load()} disabled={library.loading}>
            {library.loading ? "Connecting…" : "Try again"}
          </button>
        </div>
      )}

      <main>
        {view === "Ask" && (
          <AskView library={library} chat={chat} onOpenDocuments={() => setView("Documents")} />
        )}
        {view === "Documents" && <DocumentsView library={library} />}
        {view === "Activity" && <ActivityView />}
      </main>
    </div>
  );
}
