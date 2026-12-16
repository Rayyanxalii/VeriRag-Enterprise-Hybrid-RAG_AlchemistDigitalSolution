import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { Activity, QueryLog, UsageSummary } from "../../api/types";
import { explainReason, formatDate, formatDuration, formatNumber, formatScore } from "../../components/format";
import { StatusLabel } from "../../components/StatusLabel";

export function ActivityView() {
  const [activity, setActivity] = useState<Activity | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setActivity(await api.activity());
      setError("");
    } catch (problem) {
      setError(errorMessage(problem));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="page">
      <div className="page-header">
        <h1>Activity</h1>
        <button type="button" className="button-quiet" onClick={() => void load()}>
          Refresh
        </button>
      </div>
      {error && (
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      )}
      {!activity && !error && <p className="muted">Loading the activity…</p>}
      {activity && <Summary summary={activity.summary} />}
      {activity?.logs.length === 0 && <p className="muted">No questions yet. Every question will be listed here.</p>}
      {activity && activity.logs.length > 0 && <LogTable logs={activity.logs} />}
    </div>
  );
}

function Summary({ summary }: { summary: UsageSummary }) {
  const figures: [string, string][] = [
    ["Questions", formatNumber(summary.total_queries)],
    ["Answered", formatNumber(summary.answered)],
    ["Refused", formatNumber(summary.abstained)],
    ["Blocked", formatNumber(summary.blocked)],
    ["Errors", formatNumber(summary.errors)],
    ["Input tokens", formatNumber(summary.prompt_tokens)],
    ["Output tokens", formatNumber(summary.completion_tokens)],
    ["Average retrieval", formatDuration(summary.avg_retrieval_ms)],
    ["Average answer time", formatDuration(summary.avg_answer_ms)],
  ];
  return (
    <dl className="figures">
      {figures.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function LogTable({ logs }: { logs: QueryLog[] }) {
  return (
    <div className="table-scroll">
      <table>
        <caption>Latest {logs.length} questions</caption>
        <thead>
          <tr>
            <th>Time</th>
            <th>Question</th>
            <th>Outcome</th>
            <th className="number">Relevance</th>
            <th className="number">Retrieval</th>
            <th className="number">Total</th>
            <th className="number">Tokens</th>
          </tr>
        </thead>
        <tbody>
          {logs.map((log) => (
            <tr key={log.id}>
              <td className="nowrap">{formatDate(log.created_at)}</td>
              <td className="log-question">
                <details>
                  <summary>{log.question}</summary>
                  <p>{log.answer}</p>
                  {explainReason(log.reason) && <p className="muted small">{explainReason(log.reason)}</p>}
                  {log.citations.length > 0 && <p className="muted small">Sources: {log.citations.join("; ")}</p>}
                </details>
              </td>
              <td>
                <StatusLabel status={log.status} />
              </td>
              <td className="number">{formatScore(log.top_relevance)}</td>
              <td className="number">{formatDuration(log.retrieval_ms + log.rerank_ms)}</td>
              <td className="number">{formatDuration(log.total_ms)}</td>
              <td className="number">{formatNumber(log.prompt_tokens + log.completion_tokens)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
