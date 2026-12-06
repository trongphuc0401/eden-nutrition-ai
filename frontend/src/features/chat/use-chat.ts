"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  attachReportToThread,
  createThread as apiCreateThread,
  deleteThread as apiDeleteThread,
  fetchChatModels,
  listThreads,
  loadThread,
  renameThread as apiRenameThread,
  streamChat,
  type ChatAction,
  type ChatCard,
  type ChatGallery,
  type ChatModelList,
  type ChatThreadSummary,
  type StoredMessage,
} from "@/lib/chat-api";
import type { Profile } from "@/lib/types";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  /** assistant only: what the agent is doing / did, shown instead of a bare spinner */
  steps: string[];
  state: "streaming" | "done" | "error" | "stopped";
  cards: ChatCard[];
  /** assistant only: photos of the ingredients the answer is about, arrives before the text */
  gallery?: ChatGallery | null;
  actions: ChatAction[];
  error?: string;
  dataSource?: string;
  datasetVersion?: string | null;
  /** user only: the question an assistant answer belongs to, so "Thử lại" can resend it */
  prompt?: string;
};

const THREAD_KEY = "fresh-citrus.chat-thread";

function readThread(): string | null {
  try { return sessionStorage.getItem(THREAD_KEY); } catch { return null; }
}

function writeThread(threadId: string | null): void {
  try {
    if (threadId) sessionStorage.setItem(THREAD_KEY, threadId);
    else sessionStorage.removeItem(THREAD_KEY);
  } catch { /* storage unavailable */ }
}

const MODEL_KEY = "fresh-citrus.chat-model";

function readModel(): string | null {
  try { return localStorage.getItem(MODEL_KEY); } catch { return null; }
}

function writeModel(model: string): void {
  try { localStorage.setItem(MODEL_KEY, model); } catch { /* storage unavailable */ }
}

const newId = () => (typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : String(Date.now() + Math.random()));

function mapStoredMessages(stored: StoredMessage[]): ChatMessage[] {
  let lastUserPrompt: string | undefined;
  return stored.map((message) => {
    if (message.role === "user") lastUserPrompt = message.content;
    return {
      id: String(message.id),
      role: message.role,
      text: message.content,
      steps: [],
      state: "done",
      cards: message.metadata.cards ?? [],
      gallery: message.metadata.gallery ?? null,
      actions: message.metadata.actions ?? [],
      dataSource: message.metadata.data_source,
      datasetVersion: message.metadata.dataset_version,
      prompt: lastUserPrompt,
    };
  });
}

/** `enabled` once a user is signed in: threads live on the backend per account. */
export function useChat({ profile, selectedIds, enabled }: { profile: Profile; selectedIds: string[]; enabled: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [threadTitle, setThreadTitle] = useState<string | null>(null);
  const [threadReportId, setThreadReportId] = useState<string | null>(null);
  const [threads, setThreads] = useState<ChatThreadSummary[]>([]);
  const [modelList, setModelList] = useState<ChatModelList | null>(null);
  const [model, setModelState] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const streaming = messages.some((message) => message.state === "streaming");

  const refreshThreads = useCallback(async () => {
    if (!enabled) return;
    try {
      const list = await listThreads();
      setThreads(list);
    } catch { /* ignore */ }
  }, [enabled]);

  // Free models the backend allows; a saved choice is kept only while it is still on the list
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    void fetchChatModels().then((list) => {
      if (!active || !list) return;
      setModelList(list);
      const saved = readModel();
      setModelState(saved && list.models.some((item) => item.id === saved) ? saved : list.default);
    });
    return () => { active = false; };
  }, [enabled]);

  const setModel = useCallback((next: string) => {
    setModelState(next);
    writeModel(next);
  }, []);

  // Initial load: fetch thread list and restore active thread from sessionStorage
  useEffect(() => {
    if (!enabled) return;
    void refreshThreads();
    const saved = readThread();
    if (!saved) return;
    loadThread(saved).then((detail) => {
      if (!detail) { writeThread(null); return; }
      setThreadId(detail.thread_id);
      setThreadTitle(detail.title ?? null);
      setThreadReportId(detail.report_id ?? null);
      setMessages(mapStoredMessages(detail.messages));
    }).catch(() => undefined);
  }, [enabled, refreshThreads]);

  const selectThread = useCallback(async (targetThreadId: string) => {
    if (abortRef.current) abortRef.current.abort();
    const detail = await loadThread(targetThreadId);
    if (!detail) {
      writeThread(null);
      return;
    }
    setThreadId(detail.thread_id);
    setThreadTitle(detail.title ?? null);
    setThreadReportId(detail.report_id ?? null);
    writeThread(detail.thread_id);
    setMessages(mapStoredMessages(detail.messages));
  }, []);

  const newThread = useCallback(async (initialTitle = "Đoạn chat mới") => {
    if (abortRef.current) abortRef.current.abort();
    setMessages([]);
    setThreadReportId(null);
    if (enabled) {
      const created = await apiCreateThread(initialTitle);
      if (created) {
        setThreadId(created.thread_id);
        setThreadTitle(created.title);
        writeThread(created.thread_id);
        await refreshThreads();
        return created.thread_id;
      }
    }
    setThreadId(null);
    setThreadTitle(initialTitle);
    writeThread(null);
    return null;
  }, [enabled, refreshThreads]);

  const removeThread = useCallback(async (targetThreadId: string) => {
    const ok = await apiDeleteThread(targetThreadId);
    if (!ok) throw new Error("Không xóa được phiên chat. Vui lòng thử lại.");
    await refreshThreads();
    if (threadId === targetThreadId) {
      setMessages([]);
      setThreadId(null);
      setThreadTitle(null);
      setThreadReportId(null);
      writeThread(null);
    }
  }, [threadId, refreshThreads]);

  const renameThreadTitle = useCallback(async (targetThreadId: string, newTitle: string) => {
    await apiRenameThread(targetThreadId, newTitle);
    if (threadId === targetThreadId) setThreadTitle(newTitle);
    await refreshThreads();
  }, [threadId, refreshThreads]);

  const linkReport = useCallback(async (reportId: string) => {
    if (threadId && enabled) {
      await attachReportToThread(threadId, reportId);
      setThreadReportId(reportId);
      await refreshThreads();
    }
  }, [threadId, enabled, refreshThreads]);

  const update = (id: string, change: (message: ChatMessage) => ChatMessage) =>
    setMessages((all) => all.map((message) => (message.id === id ? change(message) : message)));

  const runStream = useCallback(async (question: string, assistantId: string) => {
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamChat({ message: question, threadId, profile, selectedIds, model }, (event) => {
        switch (event.event) {
          case "thread":
            setThreadId(event.data.thread_id);
            writeThread(event.data.thread_id);
            break;
          case "status":
            update(assistantId, (m) => ({ ...m, steps: [...m.steps.filter((s) => s !== "Đang gửi câu hỏi…"), event.data.text] }));
            break;
          case "gallery":
            update(assistantId, (m) => ({ ...m, gallery: event.data }));
            break;
          case "delta":
            update(assistantId, (m) => ({ ...m, text: m.text + event.data.text }));
            break;
          case "cards":
            update(assistantId, (m) => ({ ...m, cards: event.data.cards }));
            break;
          case "actions":
            update(assistantId, (m) => ({ ...m, actions: event.data.actions }));
            break;
          case "done":
            update(assistantId, (m) => ({ ...m, state: "done", dataSource: event.data.data_source, datasetVersion: event.data.dataset_version }));
            void refreshThreads();
            break;
          case "error":
            update(assistantId, (m) => ({ ...m, state: "error", error: event.data.message }));
            break;
        }
      }, controller.signal);
      update(assistantId, (m) => (m.state === "streaming" ? { ...m, state: "error", error: "Kết nối bị ngắt trước khi trợ lý trả lời xong. Bạn có thể thử lại." } : m));
    } catch (error) {
      const aborted = error instanceof DOMException && error.name === "AbortError";
      update(assistantId, (m) => ({
        ...m,
        state: aborted ? "stopped" : "error",
        error: aborted ? undefined : error instanceof Error ? error.message : "Trợ lý chưa trả lời được. Bạn có thể thử lại.",
      }));
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
    }
  }, [profile, selectedIds, threadId, model, refreshThreads]);

  const send = useCallback(async (text: string) => {
    const question = text.trim();
    if (!question || abortRef.current) return;
    const assistantId = newId();
    setMessages((all) => [
      ...all,
      { id: newId(), role: "user", text: question, steps: [], state: "done", cards: [], actions: [], prompt: question },
      { id: assistantId, role: "assistant", text: "", steps: ["Đang gửi câu hỏi…"], state: "streaming", cards: [], actions: [], prompt: question },
    ]);
    await runStream(question, assistantId);
  }, [runStream]);

  const retry = useCallback(async (prompt: string, targetAssistantId?: string) => {
    const question = prompt.trim();
    if (!question || abortRef.current) return;
    const last = messages[messages.length - 1];
    if (targetAssistantId && last?.id === targetAssistantId && (last.state === "error" || last.state === "stopped")) {
      update(targetAssistantId, (m) => ({
        ...m,
        text: "",
        steps: ["Đang gửi lại câu hỏi…"],
        state: "streaming",
        cards: [],
        actions: [],
        error: undefined,
      }));
      await runStream(question, targetAssistantId);
      return;
    }
    await send(question);
  }, [messages, runStream, send]);

  const stop = useCallback(() => abortRef.current?.abort(), []);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setMessages([]);
    setThreadId(null);
    setThreadTitle(null);
    setThreadReportId(null);
    writeThread(null);
  }, []);

  return {
    messages,
    streaming,
    threadId,
    threadTitle,
    threadReportId,
    threads,
    modelList,
    model,
    setModel,
    refreshThreads,
    selectThread,
    newThread,
    removeThread,
    renameThreadTitle,
    linkReport,
    send,
    retry,
    stop,
    reset,
  };
}

