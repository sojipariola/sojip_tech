import { apiFetch, downloadFile } from "./api-client";

export type NoteLinkKind = "video" | "article" | "tool" | "docs" | "example";

export type NoteLink = {
  label: string;
  url: string;
  kind: NoteLinkKind;
};

export type TeacherNote = {
  id: string;
  tenant_id: string;
  phase: string;
  topic: string | null;
  author_id: string | null;
  title: string;
  body: string;
  links: NoteLink[];
  is_published: boolean;
  pdf_downloadable: boolean;
  sent_at: string | null;
  recipient_user_ids: string[] | null;
  created_at: string;
  updated_at: string;
};

export function listNotes(includeDrafts = false, topic?: string) {
  const params = new URLSearchParams();
  if (includeDrafts) params.set("include_drafts", "true");
  if (topic) params.set("topic", topic);
  const q = params.toString() ? `?${params.toString()}` : "";
  return apiFetch<TeacherNote[]>(`/teacher-notes${q}`);
}

/**
 * Every published note for a phase — several can be live at once (e.g.
 * one per tech-curriculum topic a class is using). Pass `topic` to narrow
 * to just that topic's note.
 */
export function getNotesForPhase(phase: string, topic?: string) {
  const q = topic ? `?topic=${encodeURIComponent(topic)}` : "";
  return apiFetch<TeacherNote[]>(`/teacher-notes/phase/${phase}${q}`);
}

export function downloadNotePdf(noteId: string, filename = "teacher-note.pdf") {
  return downloadFile(`/teacher-notes/${noteId}/pdf`, filename);
}

export function createNote(payload: {
  phase: string;
  topic?: string | null;
  title: string;
  body: string;
  links: NoteLink[];
  is_published: boolean;
  pdf_downloadable?: boolean;
}) {
  return apiFetch<TeacherNote>("/teacher-notes", {
    method: "POST",
    body: payload,
  });
}

export function updateNote(
  noteId: string,
  payload: Partial<{
    topic: string | null;
    title: string;
    body: string;
    links: NoteLink[];
    is_published: boolean;
    pdf_downloadable: boolean;
  }>
) {
  return apiFetch<TeacherNote>(`/teacher-notes/${noteId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deleteNote(noteId: string) {
  return apiFetch<void>(`/teacher-notes/${noteId}`, { method: "DELETE" });
}

/**
 * Makes a published note actually visible to students — the whole
 * class (omit recipientUserIds) or a specific list of students.
 * Publishing alone never does this; see the note's own sent_at field.
 */
export function sendNote(noteId: string, recipientUserIds?: string[]) {
  return apiFetch<TeacherNote>(`/teacher-notes/${noteId}/send`, {
    method: "POST",
    body: recipientUserIds ? { recipient_user_ids: recipientUserIds } : {},
  });
}
