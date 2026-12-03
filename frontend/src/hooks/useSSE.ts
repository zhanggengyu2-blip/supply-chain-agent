"use client";

import { useRef, useCallback } from "react";
import { SSEParser } from "@/lib/sse-parser";
import { SSEEvent } from "@/lib/types";

export type StreamRequest = (onChunk: (chunk: string) => void, signal: AbortSignal) => Promise<void>;

export function useSSE(onEvent: (event: SSEEvent) => void) {
  const abortRef = useRef<AbortController | null>(null);

  const start = useCallback(
    async (request: StreamRequest) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const parser = new SSEParser();

      try {
        await request((chunk) => {
          if (controller.signal.aborted) return;
          for (const event of parser.parse(chunk)) onEvent(event);
        }, controller.signal);
        return !controller.signal.aborted;
      } catch (error) {
        if (controller.signal.aborted) return false;
        throw error;
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
      }
    },
    [onEvent]
  );

  const abort = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
  }, []);

  return { start, abort };
}
