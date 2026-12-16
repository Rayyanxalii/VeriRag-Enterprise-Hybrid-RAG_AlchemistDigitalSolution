import type { Answer, Claim } from "../../api/types";
import { explainReason, formatDuration, formatNumber } from "../../components/format";
import type { Exchange } from "../../hooks/useChat";

interface Props {
  exchange: Exchange;
  isOpen: boolean;
  onToggleEvidence: () => void;
  onOpenPassage: (chunkId: number) => void;
  onRetry: () => void;
}

export function AnswerCard({ exchange, isOpen, onToggleEvidence, onOpenPassage, onRetry }: Props) {
  const { question, scopeLabel, answer, error } = exchange;
  return (
    <article>
      <h2 className="question">{question}</h2>
      {scopeLabel && <p className="muted small">Searched only in {scopeLabel}</p>}

      <div aria-live="polite">
        {!answer && !error && <p className="pending">Searching the documents and checking the answer…</p>}
        {error && (
          <div className="notice notice-error">
            <p>{error}</p>
            <button type="button" className="button-quiet" onClick={onRetry}>
              Try again
            </button>
          </div>
        )}
        {answer && <AnswerBody answer={answer} onOpenPassage={onOpenPassage} />}
      </div>

      {answer && (
        <footer className="answer-footer">
          {answer.evidence.length > 0 && (
            <button type="button" className="button-quiet" aria-expanded={isOpen} onClick={onToggleEvidence}>
              {isOpen ? "Hide evidence" : `Retrieved evidence & relevance scores (${answer.evidence.length})`}
            </button>
          )}
          <span className="muted small">
            {formatDuration(answer.total_ms)} in total, {formatNumber(answer.prompt_tokens + answer.completion_tokens)}{" "}
            tokens
          </span>
        </footer>
      )}
    </article>
  );
}

function AnswerBody({ answer, onOpenPassage }: { answer: Answer; onOpenPassage: (chunkId: number) => void }) {
  if (answer.status !== "answered") {
    return (
      <div className={`notice notice-${answer.status}`}>
        <p>
          <strong>{answer.message}</strong>
        </p>
        {explainReason(answer.reason) && <p>{explainReason(answer.reason)}</p>}
      </div>
    );
  }
  return (
    <div className="answer">
      {answer.claims.map((claim, index) => (
        <p key={index}>
          {claim.text} <Citations claim={claim} answer={answer} onOpenPassage={onOpenPassage} />
        </p>
      ))}
      {answer.not_covered && <p className="answer-note">Not covered by the documents: {answer.not_covered}</p>}
      {answer.removed_claims > 0 && (
        <p className="answer-note">
          {answer.removed_claims} {answer.removed_claims === 1 ? "statement was" : "statements were"} removed because the
          sources did not prove {answer.removed_claims === 1 ? "it" : "them"}.
        </p>
      )}
    </div>
  );
}

function Citations(props: { claim: Claim; answer: Answer; onOpenPassage: (chunkId: number) => void }) {
  return props.claim.chunk_ids.map((chunkId) => {
    const source = props.answer.evidence.find((evidence) => evidence.chunk_id === chunkId);
    return (
      source && (
        <button
          key={chunkId}
          type="button"
          className="citation"
          title={`Show the passage from ${source.document_name}`}
          onClick={() => props.onOpenPassage(chunkId)}
        >
          [{source.citation_label}]
        </button>
      )
    );
  });
}
