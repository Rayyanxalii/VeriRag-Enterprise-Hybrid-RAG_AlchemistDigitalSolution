import { useEffect, useRef } from "react";
import type { Answer, Evidence } from "../../api/types";
import { formatDuration, formatScore } from "../../components/format";

interface Props {
  answer: Answer;
  selectedChunkId: number | null;
  onClose: () => void;
}

export function EvidenceDrawer({ answer, selectedChunkId, onClose }: Props) {
  const citedIds = new Set(answer.claims.flatMap((claim) => claim.chunk_ids));

  return (
    <aside className="drawer" aria-label="Retrieved evidence and relevance scores">
      <div className="drawer-header">
        <h2>Retrieved evidence</h2>
        <button type="button" className="button-quiet" onClick={onClose}>
          Close
        </button>
      </div>
      <dl className="timings">
        <Timing label="Hybrid search" value={answer.retrieval_ms} />
        <Timing label="Reranking" value={answer.rerank_ms} />
        <Timing label="Writing and checking" value={answer.generation_ms} />
      </dl>
      <p className="muted small">
        Scores run from 0 to 1. A question is refused right away if no passage reaches a relevance of{" "}
        {answer.min_relevance} or a similarity of {answer.min_similarity}.
      </p>
      <ol className="passages">
        {answer.evidence.map((evidence) => (
          <Passage
            key={evidence.chunk_id}
            evidence={evidence}
            isCited={citedIds.has(evidence.chunk_id)}
            isSelected={evidence.chunk_id === selectedChunkId}
          />
        ))}
      </ol>
    </aside>
  );
}

function Timing({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{formatDuration(value)}</dd>
    </div>
  );
}

function Passage(props: { evidence: Evidence; isCited: boolean; isSelected: boolean }) {
  const { evidence, isCited, isSelected } = props;
  const element = useRef<HTMLLIElement>(null);

  useEffect(() => {
    if (isSelected) element.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [isSelected]);

  return (
    <li ref={element} className={isSelected ? "passage selected" : "passage"}>
      <div className="passage-header">
        <strong>{evidence.citation_label}</strong>
        {isCited && <span className="cited-tag">Cited</span>}
      </div>
      <div className="relevance">
        <meter min={0} max={1} value={evidence.relevance} aria-label="Relevance" />
        <span>{formatScore(evidence.relevance)}</span>
      </div>
      <p className="muted small">
        {evidence.document_name}
        {evidence.section_heading && `, ${evidence.section_heading}`}
      </p>
      <p className="passage-text">{evidence.content}</p>
      <p className="muted small">
        Keyword rank {evidence.bm25_rank ?? "none"}, semantic rank {evidence.dense_rank ?? "none"}, fusion score{" "}
        {evidence.rrf_score.toFixed(4)}
        {evidence.similarity !== null && `, similarity ${formatScore(evidence.similarity)}`}
      </p>
    </li>
  );
}
