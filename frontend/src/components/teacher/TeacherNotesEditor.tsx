"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Check,
  EyeOff,
  Loader2,
  Plus,
  Save,
  Search,
  Send,
  Trash2,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { PHASE_ORDER } from "@/lib/phases";
import {
  NoteLink,
  NoteLinkKind,
  TeacherNote,
  createNote,
  deleteNote,
  listNotes,
  sendNote,
  updateNote,
} from "@/lib/teacher-notes-api";
import { getStudents, StudentSummary } from "@/lib/students-api";

import { Checkbox } from "@/components/ui/checkbox";
import { NativeSelect } from "@/components/ui/native-select";
const LINK_KINDS: NoteLinkKind[] = ["article", "video", "tool", "docs", "example"];

/** Sentinel editingKey for "creating a new note under this phase". */
const NEW_KEY = (phase: string) => `new:${phase}`;

export function TeacherNotesEditor() {
  const [notes, setNotes] = useState<TeacherNote[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editingPhase, setEditingPhase] = useState<string | null>(null);

  // Editor state for the note currently being created/edited
  const [topic, setTopic] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [links, setLinks] = useState<NoteLink[]>([]);
  const [isPublished, setIsPublished] = useState(true);
  const [pdfDownloadable, setPdfDownloadable] = useState(true);
  const [saving, setSaving] = useState(false);
  const [sendTarget, setSendTarget] = useState<TeacherNote | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const list = await listNotes(true);
      setNotes(list);
    } catch (e) {
      toast.error("Could not load notes", {
        description: e instanceof Error ? e.message : "Unknown error",
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const matchesSearch = useCallback(
    (n: TeacherNote) => {
      const q = search.trim().toLowerCase();
      if (!q) return true;
      return (
        n.title.toLowerCase().includes(q) ||
        (n.topic ?? "").toLowerCase().includes(q)
      );
    },
    [search]
  );

  const notesByPhase = useMemo(() => {
    const map: Record<string, TeacherNote[]> = {};
    for (const phase of PHASE_ORDER) map[phase] = [];
    for (const n of notes) {
      if (map[n.phase]) map[n.phase].push(n);
    }
    return map;
  }, [notes]);

  function startCreate(phase: string) {
    setTopic("");
    setTitle("");
    setBody("");
    setLinks([]);
    setIsPublished(true);
    setPdfDownloadable(true);
    setEditingPhase(phase);
    setEditingKey(NEW_KEY(phase));
  }

  function startEdit(note: TeacherNote) {
    setTopic(note.topic ?? "");
    setTitle(note.title);
    setBody(note.body);
    setLinks(note.links || []);
    setIsPublished(note.is_published);
    setPdfDownloadable(note.pdf_downloadable);
    setEditingPhase(note.phase);
    setEditingKey(note.id);
  }

  function cancelEdit() {
    setEditingKey(null);
    setEditingPhase(null);
    setTopic("");
    setTitle("");
    setBody("");
    setLinks([]);
  }

  async function save() {
    if (!editingKey || !editingPhase) return;
    if (title.trim().length < 3) {
      toast.error("Title is required");
      return;
    }
    if (body.trim().length < 10) {
      toast.error("Body must be at least 10 characters");
      return;
    }

    setSaving(true);
    try {
      const isCreating = editingKey === NEW_KEY(editingPhase);
      if (isCreating) {
        await createNote({
          phase: editingPhase,
          topic: topic.trim() || undefined,
          title: title.trim(),
          body: body.trim(),
          links,
          is_published: isPublished,
          pdf_downloadable: pdfDownloadable,
        });
        toast.success("Note created");
      } else {
        await updateNote(editingKey, {
          topic: topic.trim() || undefined,
          title: title.trim(),
          body: body.trim(),
          links,
          is_published: isPublished,
          pdf_downloadable: pdfDownloadable,
        });
        toast.success("Note updated");
      }
      cancelEdit();
      await load();
    } catch (e) {
      toast.error("Could not save", {
        description: e instanceof Error ? e.message : "Unknown error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function remove(noteId: string) {
    if (!confirm("Delete this note?")) return;
    try {
      await deleteNote(noteId);
      toast.success("Note deleted");
      await load();
    } catch (e) {
      toast.error("Could not delete", {
        description: e instanceof Error ? e.message : "Unknown error",
      });
    }
  }

  function addLink() {
    setLinks([...links, { label: "", url: "", kind: "article" }]);
  }

  function updateLink(i: number, patch: Partial<NoteLink>) {
    setLinks(links.map((l, idx) => (idx === i ? { ...l, ...patch } : l)));
  }

  function removeLink(i: number) {
    setLinks(links.filter((_, idx) => idx !== i));
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin text-terracotta-500" />
      </div>
    );
  }

  function renderEditorForm() {
    return (
      <div className="px-5 py-4 space-y-4 bg-terracotta-50/30">
        <div className="grid grid-cols-[1fr_auto] gap-3">
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">
              Title
            </Label>
            <Input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., How to write a strong Problem statement"
            />
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">
              Topic (optional)
            </Label>
            <Input
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. js-react"
              className="w-40"
            />
          </div>
        </div>

        <div>
          <Label className="text-xs text-slate-600 mb-1.5 block">
            Body
          </Label>
          <Textarea
            value={body}
            onChange={(e) => setBody(e.target.value)}
            rows={6}
            placeholder="Write the note. Markdown is fine — this renders as the note body and as the downloadable PDF."
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-2">
            <Label className="text-xs text-slate-600">
              Links ({links.length})
            </Label>
            <Button variant="link" size="inline"
       onClick={addLink}
       disabled={links.length >= 20}
       className="gap-1">
              <Plus className="w-3 h-3" />
              Add link
            </Button>
          </div>
          {links.length === 0 ? (
            <p className="text-[11px] text-slate-400 italic">
              No links yet. Add articles, videos, tools, or docs.
            </p>
          ) : (
            <div className="space-y-2">
              {links.map((link, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2 bg-white rounded-lg p-2"
                >
                  <NativeSelect size="sm"
                    value={link.kind}
                    onChange={(e) =>
                      updateLink(i, {
                        kind: e.target.value as NoteLinkKind,
                      })
                    }
                    className="shrink-0"
                  >
                    {LINK_KINDS.map((k) => (
                      <option key={k} value={k}>
                        {k}
                      </option>
                    ))}
                  </NativeSelect>
                  <Input
                    value={link.label}
                    onChange={(e) =>
                      updateLink(i, { label: e.target.value })
                    }
                    placeholder="Label"
                    className="text-xs h-8"
                  />
                  <Input
                    value={link.url}
                    onChange={(e) =>
                      updateLink(i, { url: e.target.value })
                    }
                    placeholder="https://…"
                    className="text-xs h-8 font-mono"
                  />
                  <Button variant="ghost" size="icon-sm"
      onClick={() => removeLink(i)}
      className="hover:text-red-600 shrink-0">
                    <X className="w-3.5 h-3.5" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between pt-3 border-t border-terracotta-100">
          <div className="flex items-center gap-4">
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
              <Checkbox
                checked={isPublished}
                onChange={(e) => setIsPublished(e.target.checked)}
              />
              Push to students (published)
            </label>
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
              <Checkbox
                checked={pdfDownloadable}
                onChange={(e) => setPdfDownloadable(e.target.checked)}
              />
              Offer as PDF download
            </label>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={cancelEdit} disabled={saving}>
              Cancel
            </Button>
            <Button onClick={save} disabled={saving}>
              {saving ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Save className="w-3.5 h-3.5" />
              )}
              Save
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="relative max-w-xs">
        <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter by title or topic…"
          className="pl-8 h-9 text-xs"
        />
      </div>

      {PHASE_ORDER.map((phase) => {
        const phaseNotes = notesByPhase[phase].filter(matchesSearch);
        if (search.trim() && phaseNotes.length === 0) return null;

        return (
          <div
            key={phase}
            className="bg-white border border-slate-200 rounded-xl overflow-hidden"
          >
            <div className="px-5 py-3 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="phase-chip capitalize">{phase}</span>
                <span className="text-[10px] uppercase tracking-wide font-semibold text-slate-400">
                  {phaseNotes.length === 0
                    ? "No notes yet"
                    : `${phaseNotes.length} note${phaseNotes.length === 1 ? "" : "s"}`}
                </span>
              </div>
              {editingKey !== NEW_KEY(phase) && (
                <button
                  onClick={() => startCreate(phase)}
                  className="text-xs font-medium text-terracotta-600 hover:text-terracotta-700 px-2.5 py-1 rounded hover:bg-terracotta-50 transition inline-flex items-center gap-1"
                >
                  <Plus className="w-3 h-3" />
                  Add note
                </button>
              )}
            </div>

            {editingKey === NEW_KEY(phase) && renderEditorForm()}

            {phaseNotes.map((note) => {
              const isEditing = editingKey === note.id;
              return (
                <div key={note.id} className="border-t border-slate-100">
                  <div className="px-5 py-3 flex items-center justify-between">
                    <div className="flex items-center gap-3 min-w-0">
                      {note.is_published ? (
                        <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-wide font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded shrink-0">
                          <Check className="w-3 h-3" strokeWidth={3} />
                          Published
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-wide font-semibold text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded shrink-0">
                          <EyeOff className="w-3 h-3" />
                          Draft
                        </span>
                      )}
                      {note.topic && (
                        <span className="text-[10px] font-mono text-slate-400 shrink-0">
                          {note.topic}
                        </span>
                      )}
                      {note.is_published && <SentBadge note={note} />}
                      <span className="text-xs text-slate-700 truncate">
                        {note.title}
                      </span>
                    </div>
                    {!isEditing && (
                      <div className="flex items-center gap-2 shrink-0">
                        <Button variant="ghost" size="icon-sm"
                onClick={() => remove(note.id)}
                className="hover:text-red-600"
                title="Delete">
                          <Trash2 className="w-3.5 h-3.5" />
                        </Button>
                        {note.is_published && (
                          <button
                            onClick={() => setSendTarget(note)}
                            className="text-xs font-medium text-terracotta-600 hover:text-terracotta-700 px-2.5 py-1 rounded hover:bg-terracotta-50 transition inline-flex items-center gap-1"
                          >
                            <Send className="w-3 h-3" />
                            Send
                          </button>
                        )}
                        <button
                          onClick={() => startEdit(note)}
                          className="text-xs font-medium text-terracotta-600 hover:text-terracotta-700 px-2.5 py-1 rounded hover:bg-terracotta-50 transition"
                        >
                          Edit
                        </button>
                      </div>
                    )}
                  </div>
                  {isEditing && renderEditorForm()}
                </div>
              );
            })}
          </div>
        );
      })}

      {sendTarget && (
        <SendDialog
          note={sendTarget}
          onClose={() => setSendTarget(null)}
          onSent={() => {
            setSendTarget(null);
            load();
          }}
        />
      )}
    </div>
  );
}

function SentBadge({ note }: { note: TeacherNote }) {
  if (!note.sent_at) {
    return (
      <span className="text-[10px] uppercase tracking-wide font-semibold text-slate-400 shrink-0">
        Not sent yet
      </span>
    );
  }
  const count = note.recipient_user_ids?.length;
  return (
    <span className="text-[10px] uppercase tracking-wide font-semibold text-blue-700 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded shrink-0">
      {count ? `Sent to ${count} student${count === 1 ? "" : "s"}` : "Sent to everyone"}
    </span>
  );
}

function SendDialog({
  note,
  onClose,
  onSent,
}: {
  note: TeacherNote;
  onClose: () => void;
  onSent: () => void;
}) {
  const [mode, setMode] = useState<"everyone" | "selected">(
    note.recipient_user_ids?.length ? "selected" : "everyone"
  );
  const [students, setStudents] = useState<StudentSummary[]>([]);
  const [loadingStudents, setLoadingStudents] = useState(true);
  const [selected, setSelected] = useState<Set<string>>(
    new Set(note.recipient_user_ids ?? [])
  );
  const [sending, setSending] = useState(false);

  useEffect(() => {
    getStudents()
      .then(setStudents)
      .catch(() => toast.error("Could not load the student roster"))
      .finally(() => setLoadingStudents(false));
  }, []);

  function toggle(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function submit() {
    if (mode === "selected" && selected.size === 0) {
      toast.error("Select at least one student, or choose \u201cEntire class\u201d");
      return;
    }
    setSending(true);
    try {
      await sendNote(note.id, mode === "selected" ? Array.from(selected) : undefined);
      toast.success(
        mode === "selected"
          ? `Sent to ${selected.size} student${selected.size === 1 ? "" : "s"}`
          : "Sent to the whole class"
      );
      onSent();
    } catch (e) {
      toast.error("Could not send", {
        description: e instanceof Error ? e.message : "Unknown error",
      });
    } finally {
      setSending(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Send &ldquo;{note.title}&rdquo;</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-2">
          <div className="flex gap-2">
            <button
              onClick={() => setMode("everyone")}
              className={`flex-1 text-xs font-medium px-3 py-2 rounded-lg border transition ${
                mode === "everyone"
                  ? "bg-terracotta-500 text-white border-terracotta-500"
                  : "bg-white text-slate-600 border-slate-200 hover:border-terracotta-300"
              }`}
            >
              Entire class
            </button>
            <button
              onClick={() => setMode("selected")}
              className={`flex-1 text-xs font-medium px-3 py-2 rounded-lg border transition ${
                mode === "selected"
                  ? "bg-terracotta-500 text-white border-terracotta-500"
                  : "bg-white text-slate-600 border-slate-200 hover:border-terracotta-300"
              }`}
            >
              Selected students
            </button>
          </div>

          {mode === "selected" && (
            <div className="max-h-64 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
              {loadingStudents ? (
                <div className="p-4 flex justify-center">
                  <Loader2 className="w-4 h-4 animate-spin text-slate-400" />
                </div>
              ) : students.length === 0 ? (
                <p className="p-4 text-xs text-slate-400 text-center">No students yet.</p>
              ) : (
                students.map((s) => (
                  <label
                    key={s.id}
                    className="flex items-center gap-2.5 px-3 py-2 text-sm text-slate-700 cursor-pointer hover:bg-slate-50"
                  >
                    <Checkbox checked={selected.has(s.id)} onChange={() => toggle(s.id)} />
                    {s.full_name}
                    <span className="text-xs text-slate-400 ml-auto">{s.email}</span>
                  </label>
                ))
              )}
            </div>
          )}
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={sending}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={sending}>
            {sending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
            Send
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
