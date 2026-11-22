"use client";

import { FormEvent, useEffect, useState } from "react";
import { fetchYalaBlocks, ParkBlock, publishOfficerUpdate } from "@/lib/api";

interface OfficerPanelProps {
  token: string | null;
}

export function OfficerPanel({ token }: OfficerPanelProps) {
  const [message, setMessage] = useState("Close Yala Block 1 for 3 days due to flooding");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [reply, setReply] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [blocks, setBlocks] = useState<ParkBlock[]>([]);
  const [isLoadingBlocks, setIsLoadingBlocks] = useState(true);

  async function refreshBlocks() {
    setIsLoadingBlocks(true);
    try {
      const data = await fetchYalaBlocks();
      setBlocks(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load park blocks");
    } finally {
      setIsLoadingBlocks(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    fetchYalaBlocks()
      .then((data) => {
        if (!cancelled) {
          setBlocks(data);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load park blocks");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoadingBlocks(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) {
      setError("Sign in with WSO2 (or paste an officer token) before publishing.");
      return;
    }
    setError(null);
    setReply(null);
    setIsSubmitting(true);
    try {
      const result = await publishOfficerUpdate(token, message, sessionId);
      setSessionId(result.session_id);
      setReply(result.reply || "Park state update processed.");
      await refreshBlocks();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to publish update");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="rounded-lg border border-border bg-surface p-6">
        <h2 className="text-lg font-semibold text-foreground">Officer Command Box</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Publish live operational changes in plain language to the sovereign MCP gateway.
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label htmlFor="officer-message" className="block text-sm font-medium text-foreground">
              Operational Directive
            </label>
            <textarea
              id="officer-message"
              rows={3}
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              className="mt-1.5 w-full rounded-md border border-border bg-background p-3 text-sm text-foreground"
              placeholder="Close Yala Block 1 for 3 days due to flooding"
              required
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setMessage("Close Yala Block 1 for 3 days due to flooding")}
              className="rounded border border-border px-3 py-1.5 text-xs font-medium text-foreground"
            >
              Preset: Flood Closure
            </button>
            <button
              type="button"
              onClick={() => setMessage("Reopen Yala Block 1 immediately")}
              className="rounded border border-border px-3 py-1.5 text-xs font-medium text-foreground"
            >
              Preset: Reopen Block 1
            </button>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-50"
          >
            {isSubmitting ? "Publishing..." : "Publish Live State"}
          </button>
        </form>

        {error && (
          <p className="mt-4 rounded border border-destructive p-3 text-sm text-destructive">
            Error: {error}
          </p>
        )}
        {reply && (
          <div className="mt-4 rounded border border-border bg-background p-3">
            <p className="text-xs font-medium uppercase tracking-wide text-success">
              Agent Confirmation
            </p>
            <p className="mt-1 whitespace-pre-wrap text-sm text-foreground">{reply}</p>
          </div>
        )}
      </section>

      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-center justify-between gap-2">
          <h2 id="yala-status-heading" className="text-lg font-semibold text-foreground">
            Live Yala Park Status
          </h2>
          <button
            type="button"
            onClick={() => void refreshBlocks()}
            className="rounded border border-border px-3 py-1 text-xs font-medium text-foreground"
          >
            {isLoadingBlocks ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-labelledby="yala-status-heading"
          className="table-wrapper mt-4 rounded-md border border-border bg-background"
        >
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Live operational status of Yala park blocks</caption>
            <thead>
              <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                <th scope="col" className="px-3 py-2.5">
                  Block
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Status
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Reason
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Updated By
                </th>
              </tr>
            </thead>
            <tbody>
              {blocks.map((block) => (
                <tr key={block.block_code} className="border-b border-border last:border-b-0">
                  <th scope="row" className="px-3 py-2.5 font-medium text-foreground">
                    {block.block_code}
                  </th>
                  <td className="px-3 py-2.5">
                    <span
                      className={
                        block.status === "OPEN"
                          ? "font-mono text-xs font-semibold text-success"
                          : "font-mono text-xs font-semibold text-destructive"
                      }
                    >
                      {block.status}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground">{block.reason ?? "-"}</td>
                  <td className="px-3 py-2.5 font-mono text-xs text-muted-foreground">
                    {block.updated_by}
                  </td>
                </tr>
              ))}
              {blocks.length === 0 && !isLoadingBlocks && (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-center text-muted-foreground">
                    No park blocks found. Ensure gov-mcp-gateway is running.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
