"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";
const KEY_STORAGE = "agenthive-outreach-admin-key";

interface AgentAction {
  id: string;
  created_at: string;
  agent: string;
  action_type: string;
  prospect_id: string | null;
  status: string;
  input_payload: { reply_text?: string };
  output_payload: { draft?: string; classification?: string; effect?: string };
  guardrail_flags: string[];
  decided_by: string | null;
}

const STATUSES = ["pending_approval", "blocked", "approved", "auto", "rejected"] as const;

export default function AgentsQueuePage() {
  const [adminKey, setAdminKey] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [status, setStatus] = useState<string>("pending_approval");
  const [actions, setActions] = useState<AgentAction[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    // Admin key lives in sessionStorage only: cleared when the tab closes.
    setAdminKey(sessionStorage.getItem(KEY_STORAGE) ?? "");
  }, []);

  const call = useCallback(
    async (path: string, init?: RequestInit) => {
      const res = await fetch(`${API_BASE}/api/v1/agents${path}`, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          "X-Outreach-Admin-Key": adminKey,
          ...(init?.headers ?? {}),
        },
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(
          typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`,
        );
      }
      return res.json();
    },
    [adminKey],
  );

  const load = useCallback(async () => {
    if (!adminKey) return;
    try {
      setError(null);
      setActions(await call(`/admin/actions?status=${status}&limit=100`));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [adminKey, call, status]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveKey = (value: string) => {
    setAdminKey(value);
    sessionStorage.setItem(KEY_STORAGE, value);
  };

  const decide = async (id: string, decision: "approve" | "reject") => {
    if (!reviewer.trim()) {
      setError("Enter your name as reviewer before approving or rejecting.");
      return;
    }
    setBusyId(id);
    try {
      setError(null);
      await call(`/admin/actions/${id}/${decision}`, {
        method: "POST",
        body: JSON.stringify({ decided_by: reviewer.trim() }),
      });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-semibold">Agent approval queue</h1>
        <p className="text-sm text-muted-foreground">
          Review drafts written by the AI sales agents. Approving sends the draft
          (dry-run unless sending is enabled on the server).
        </p>
      </header>

      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          type="password"
          placeholder="Outreach admin key"
          value={adminKey}
          onChange={(e) => saveKey(e.target.value)}
          autoComplete="off"
        />
        <Input
          placeholder="Your name (recorded in the audit log)"
          value={reviewer}
          onChange={(e) => setReviewer(e.target.value)}
        />
      </div>

      <div className="flex flex-wrap gap-2">
        {STATUSES.map((s) => (
          <Button
            key={s}
            size="sm"
            variant={s === status ? "default" : "outline"}
            onClick={() => setStatus(s)}
          >
            {s.replace("_", " ")}
          </Button>
        ))}
        <Button size="sm" variant="ghost" onClick={() => void load()}>
          Refresh
        </Button>
      </div>

      {error && (
        <p role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      {adminKey && actions.length === 0 && !error && (
        <p className="text-sm text-muted-foreground">No actions with status “{status}”.</p>
      )}

      {actions.map((a) => (
        <Card key={a.id}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-base">
              {a.agent} · {a.action_type}
            </CardTitle>
            <Badge variant={a.status === "blocked" ? "destructive" : "secondary"}>
              {a.status.replace("_", " ")}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="text-xs text-muted-foreground">
              {new Date(a.created_at).toLocaleString()} · prospect {a.prospect_id ?? "n/a"}
              {a.decided_by ? ` · decided by ${a.decided_by}` : ""}
            </p>
            {a.input_payload.reply_text && (
              <blockquote className="border-l-2 pl-3 italic">
                {a.input_payload.reply_text}
              </blockquote>
            )}
            {a.output_payload.draft && (
              <pre className="whitespace-pre-wrap rounded bg-muted p-3 font-sans">
                {a.output_payload.draft}
              </pre>
            )}
            {a.guardrail_flags.length > 0 && (
              <p className="text-red-700">Guardrail flags: {a.guardrail_flags.join("; ")}</p>
            )}
            {a.status === "pending_approval" && (
              <div className="flex gap-2">
                <Button size="sm" disabled={busyId === a.id} onClick={() => void decide(a.id, "approve")}>
                  Approve and send
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busyId === a.id}
                  onClick={() => void decide(a.id, "reject")}
                >
                  Reject
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </main>
  );
}
