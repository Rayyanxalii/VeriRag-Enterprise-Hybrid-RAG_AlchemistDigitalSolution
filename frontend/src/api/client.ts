// The only file that talks to the backend.

import type { Activity, Answer, AppConfig, LibraryDocument, SearchScope } from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

const UNREACHABLE =
  "The server did not respond. Free hosting puts it to sleep when nobody uses it, and waking up takes about a minute.";

async function request(path: string, options?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api${path}`, options);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!response.ok) throw new Error(await readError(response));
  return response;
}

async function readError(response: Response): Promise<string> {
  const body = await response.json().catch(() => null);
  if (typeof body?.detail === "string") return body.detail;
  if (response.status === 422) return "The request was not valid. Please check your input.";
  return `The server reported a problem (status ${response.status}). Please try again.`;
}

async function getJson<T>(path: string): Promise<T> {
  return (await request(path)).json();
}

function adminHeaders(password: string): HeadersInit {
  return password ? { "X-Admin-Password": password } : {};
}

export const api = {
  config: () => getJson<AppConfig>("/config"),
  documents: () => getJson<LibraryDocument[]>("/documents"),
  activity: () => getJson<Activity>("/activity"),

  async ask(question: string, scope: SearchScope): Promise<Answer> {
    const response = await request("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        document_id: scope.documentId || null,
        department: scope.department || null,
      }),
    });
    return response.json();
  },

  async upload(file: File, department: string, password: string): Promise<LibraryDocument> {
    const form = new FormData();
    form.append("file", file);
    form.append("department", department);
    const response = await request("/documents", { method: "POST", headers: adminHeaders(password), body: form });
    return response.json();
  },

  async deleteDocument(id: string, password: string): Promise<void> {
    await request(`/documents/${id}`, { method: "DELETE", headers: adminHeaders(password) });
  },
};

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}
