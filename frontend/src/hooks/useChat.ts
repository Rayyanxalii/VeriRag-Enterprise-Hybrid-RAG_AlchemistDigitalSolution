import { useCallback, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { Answer, SearchScope } from "../api/types";

export interface Exchange {
  id: number;
  question: string;
  scope: SearchScope;
  scopeLabel: string;
  answer?: Answer;
  error?: string;
}

/** Keeps the conversation. Every question is independent: earlier ones are not sent to the server. */
export function useChat() {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);

  const send = useCallback(async (id: number, question: string, scope: SearchScope) => {
    const update = (change: Partial<Exchange>) =>
      setExchanges((all) => all.map((exchange) => (exchange.id === id ? { ...exchange, ...change } : exchange)));
    try {
      update({ answer: await api.ask(question, scope) });
    } catch (problem) {
      update({ error: errorMessage(problem) });
    }
  }, []);

  const ask = useCallback(
    (question: string, scope: SearchScope, scopeLabel: string) => {
      const id = Date.now();
      setExchanges((all) => [...all, { id, question, scope, scopeLabel }]);
      void send(id, question, scope);
    },
    [send],
  );

  const retry = useCallback(
    (exchange: Exchange) => {
      setExchanges((all) => all.map((item) => (item.id === exchange.id ? { ...item, error: undefined } : item)));
      void send(exchange.id, exchange.question, exchange.scope);
    },
    [send],
  );

  const busy = exchanges.some((exchange) => !exchange.answer && !exchange.error);
  return { exchanges, ask, retry, busy };
}
