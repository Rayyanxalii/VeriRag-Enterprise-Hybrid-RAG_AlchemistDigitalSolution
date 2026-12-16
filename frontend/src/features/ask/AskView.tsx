import { useEffect, useRef, useState } from "react";
import type { useChat } from "../../hooks/useChat";
import type { useLibrary } from "../../hooks/useLibrary";
import { AnswerCard } from "./AnswerCard";
import { Composer } from "./Composer";
import { EvidenceDrawer } from "./EvidenceDrawer";

interface Props {
  library: ReturnType<typeof useLibrary>;
  chat: ReturnType<typeof useChat>;
  onOpenDocuments: () => void;
}

/** Which answer the drawer shows, and which passage was clicked. */
interface OpenEvidence {
  exchangeId: number;
  chunkId: number | null;
}

export function AskView({ library, chat, onOpenDocuments }: Props) {
  const [open, setOpen] = useState<OpenEvidence | null>(null);
  const lastExchange = useRef<HTMLDivElement>(null);
  const { exchanges } = chat;
  const last = exchanges.at(-1);
  const lastIsDone = Boolean(last?.answer || last?.error);

  useEffect(() => {
    lastExchange.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [exchanges.length, lastIsDone]); // Again when the answer arrives, because it needs more room.

  const readyDocuments = library.documents.filter((document) => document.status === "ready");
  const openExchange = exchanges.find((exchange) => exchange.id === open?.exchangeId);

  return (
    <div className={openExchange?.answer ? "ask with-drawer" : "ask"}>
      <section className="conversation" aria-label="Conversation">
        <div className="messages">
          {exchanges.length === 0 && (
            <EmptyState
              loading={library.loading}
              documentCount={readyDocuments.length}
              onOpenDocuments={onOpenDocuments}
            />
          )}
          {exchanges.map((exchange, index) => (
            <div key={exchange.id} ref={index === exchanges.length - 1 ? lastExchange : undefined} className="exchange">
              <AnswerCard
                exchange={exchange}
                isOpen={open?.exchangeId === exchange.id}
                onToggleEvidence={() =>
                  setOpen(open?.exchangeId === exchange.id ? null : { exchangeId: exchange.id, chunkId: null })
                }
                onOpenPassage={(chunkId) => setOpen({ exchangeId: exchange.id, chunkId })}
                onRetry={() => chat.retry(exchange)}
              />
            </div>
          ))}
        </div>
        <Composer
          documents={readyDocuments}
          departments={library.config?.departments ?? []}
          disabled={chat.busy || readyDocuments.length === 0}
          onAsk={chat.ask}
        />
      </section>

      {openExchange?.answer && open && (
        <EvidenceDrawer
          key={openExchange.id}
          answer={openExchange.answer}
          selectedChunkId={open.chunkId}
          onClose={() => setOpen(null)}
        />
      )}
    </div>
  );
}

function EmptyState(props: { loading: boolean; documentCount: number; onOpenDocuments: () => void }) {
  if (props.loading) return <p className="empty-state muted">Connecting to the server…</p>;
  if (props.documentCount === 0) {
    return (
      <div className="empty-state">
        <h1>Add a document to get started</h1>
        <p>Answers come only from documents in the library, and it has no indexed documents yet.</p>
        <button type="button" className="button" onClick={props.onOpenDocuments}>
          Go to Documents
        </button>
      </div>
    );
  }
  return (
    <div className="empty-state">
      <h1>
        Ask your documents, <mark>see the proof</mark>
      </h1>
      <p>
        Every statement links to the passage it comes from. If the {props.documentCount} indexed{" "}
        {props.documentCount === 1 ? "document does" : "documents do"} not contain the answer, you will be told so.
      </p>
    </div>
  );
}
