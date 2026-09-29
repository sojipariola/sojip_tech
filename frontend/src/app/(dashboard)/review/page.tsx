"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Users } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  getReviewQueue,
  submitValidation,
  type ReviewQueueItem,
} from "@/lib/review-api";
import { ApiError } from "@/lib/api-client";

export default function ReviewQueuePage() {
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState<string | null>(null);
  const [done, setDone] = useState<Set<string>>(new Set());

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const queue = await getReviewQueue();
      setItems(queue);
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't load the review queue.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmit(item: ReviewQueueItem) {
    const comment = (drafts[item.project_id] ?? "").trim();
    if (comment.length < 5) return;
    setSubmitting(item.project_id);
    try {
      await submitValidation(item.project_id, comment);
      setDone((prev) => new Set(prev).add(item.project_id));
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't submit your review.");
    } finally {
      setSubmitting(null);
    }
  }

  const remaining = items.filter((i) => !done.has(i.project_id));

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Peer Review</span>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Users className="w-7 h-7 text-terracotta-500" />
            Review Queue
          </h1>
          <p className="mt-2 text-slate-500">
            Classmates' Idea-phase canvases waiting for a third opinion. You'll only
            ever see the canvas here &mdash; nothing about their project past the Idea
            phase.
          </p>
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading&hellip;
          </div>
        )}
        {error && <p className="text-red-600 mb-4">{error}</p>}

        {!loading && !error && remaining.length === 0 && (
          <Card>
            <CardContent className="py-12 text-center text-slate-500">
              Nothing needs review right now &mdash; check back later.
            </CardContent>
          </Card>
        )}

        <div className="space-y-4">
          {remaining.map((item) => (
            <Card key={item.project_id}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{item.project_name}</CardTitle>
                  <span className="text-xs text-slate-400">
                    by {item.owner_name} &middot; {item.validation_count}/3 validations
                  </span>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {item.canvas && (
                  <div className="space-y-2 text-sm">
                    <div>
                      <span className="font-medium text-slate-700">Problem: </span>
                      <span className="text-slate-600">{item.canvas.problem}</span>
                    </div>
                    <div>
                      <span className="font-medium text-slate-700">Solution: </span>
                      <span className="text-slate-600">{item.canvas.solution}</span>
                    </div>
                    <div>
                      <span className="font-medium text-slate-700">Unique Value: </span>
                      <span className="text-slate-600">{item.canvas.unique_value}</span>
                    </div>
                    <div>
                      <span className="font-medium text-slate-700">Unfair Advantage: </span>
                      <span className="text-slate-600">{item.canvas.unfair_advantage}</span>
                    </div>
                  </div>
                )}

                <Textarea
                  value={drafts[item.project_id] ?? ""}
                  onChange={(e) =>
                    setDrafts((prev) => ({ ...prev, [item.project_id]: e.target.value }))
                  }
                  rows={2}
                  placeholder="Is the problem specific to one person? What would make you doubt this idea?"
                  className="text-sm resize-none"
                />
                <div className="flex justify-end">
                  <Button
                    size="sm"
                    disabled={
                      submitting === item.project_id ||
                      (drafts[item.project_id] ?? "").trim().length < 5
                    }
                    onClick={() => handleSubmit(item)}
                  >
                    {submitting === item.project_id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    )}
                    Submit review
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </main>
    </div>
  );
}
