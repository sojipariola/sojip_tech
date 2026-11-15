"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2, Rocket, Users } from "lucide-react";
import { toast } from "sonner";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/authStore";
import {
  getStudentProjects,
  getStudents,
  notifyProjectViewed,
  pushProject,
  type StudentProject,
  type StudentSummary,
} from "@/lib/students-api";
import { ApiError } from "@/lib/api-client";
import { PHASE_LABEL } from "@/lib/phases";

const TIERS = ["beginner", "intermediate", "advanced", "professional", "expert"] as const;
const TIER_LABEL: Record<string, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
  professional: "Professional",
  expert: "Expert",
};

export default function StudentsPage() {
  const { user } = useAuthStore();
  const [students, setStudents] = useState<StudentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [target, setTarget] = useState<StudentSummary | null>(null);
  const [projectsFor, setProjectsFor] = useState<StudentSummary | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await getStudents();
      setStudents(data);
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't load the student roster.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (user && user.role !== "teacher" && user.role !== "admin") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-offwhite">
        <div className="text-center max-w-md">
          <Users className="w-8 h-8 text-slate-300 mx-auto mb-3" />
          <p className="text-slate-600 mb-4">
            Only teachers and admins can view the student roster.
          </p>
          <Link
            href="/dashboard"
            className="text-terracotta-600 hover:text-terracotta-700 font-medium text-sm"
          >
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Students</span>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Users className="w-7 h-7 text-terracotta-500" />
            Students
          </h1>
          <p className="mt-2 text-slate-500">
            Every student in your institution. Push a fresh project straight
            to any of them — it starts as an empty Idea-phase canvas, same
            as if they'd created it themselves.
          </p>
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading&hellip;
          </div>
        )}
        {error && <p className="text-red-600 mb-4">{error}</p>}

        {!loading && !error && students.length === 0 && (
          <Card>
            <CardContent className="py-12 text-center text-slate-500">
              No students in this institution yet.
            </CardContent>
          </Card>
        )}

        <div className="space-y-2">
          {students.map((s) => (
            <div
              key={s.id}
              className="bg-white border border-slate-200 rounded-xl px-5 py-4 flex items-center justify-between gap-4"
            >
              <div className="min-w-0">
                <div className="font-medium text-slate-900 truncate">{s.full_name}</div>
                <div className="text-xs text-slate-500 truncate">{s.email}</div>
              </div>
              <div className="flex items-center gap-4 shrink-0">
                <span className="text-[10px] uppercase tracking-wide font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                  {TIER_LABEL[s.skill_tier] ?? s.skill_tier}
                </span>
                <button
                  onClick={() => setProjectsFor(s)}
                  disabled={s.project_count === 0}
                  className="text-xs text-slate-400 underline decoration-dotted hover:text-terracotta-600 hover:decoration-terracotta-400 transition disabled:no-underline disabled:hover:text-slate-400 disabled:cursor-default"
                >
                  {s.project_count} project{s.project_count === 1 ? "" : "s"}
                </button>
                <Button size="sm" variant="outline" onClick={() => setTarget(s)}>
                  <Rocket className="w-3.5 h-3.5" />
                  Push project
                </Button>
              </div>
            </div>
          ))}
        </div>
      </main>

      {target && (
        <PushProjectDialog
          student={target}
          onClose={() => setTarget(null)}
          onPushed={() => {
            setTarget(null);
            load();
          }}
        />
      )}

      {projectsFor && (
        <StudentProjectsDialog
          student={projectsFor}
          onClose={() => setProjectsFor(null)}
        />
      )}
    </div>
  );
}

function StudentProjectsDialog({
  student,
  onClose,
}: {
  student: StudentSummary;
  onClose: () => void;
}) {
  const router = useRouter();
  const [projects, setProjects] = useState<StudentProject[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getStudentProjects(student.id)
      .then((r) => setProjects(r.projects))
      .catch((e) =>
        toast.error("Could not load projects", {
          description: e instanceof ApiError ? e.detail : "Unknown error",
        })
      )
      .finally(() => setLoading(false));
  }, [student.id]);

  async function openProject(p: StudentProject) {
    // Let the student know a teacher opened their work before navigating
    // — best-effort: a failed notification shouldn't block viewing it.
    try {
      await notifyProjectViewed(p.id);
    } catch {
      // intentionally swallowed
    }
    onClose();
    router.push(`/projects/${p.slug}/${p.current_phase}`);
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{student.full_name}&rsquo;s projects</DialogTitle>
        </DialogHeader>

        <div className="py-2">
          {loading ? (
            <div className="flex justify-center py-8">
              <Loader2 className="w-5 h-5 animate-spin text-slate-400" />
            </div>
          ) : projects.length === 0 ? (
            <p className="text-sm text-slate-400 text-center py-8">No projects yet.</p>
          ) : (
            <div className="space-y-1.5 max-h-80 overflow-y-auto">
              {projects.map((p) => (
                <button
                  key={p.id}
                  onClick={() => openProject(p)}
                  className="w-full text-left bg-white border border-slate-200 rounded-lg px-4 py-3 hover:border-terracotta-300 hover:shadow-sm transition flex items-center justify-between gap-3"
                >
                  <span className="font-medium text-slate-900 truncate">{p.name}</span>
                  <span className="phase-chip shrink-0">
                    {PHASE_LABEL[p.current_phase as keyof typeof PHASE_LABEL] ?? p.current_phase}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function PushProjectDialog({
  student,
  onClose,
  onPushed,
}: {
  student: StudentSummary;
  onClose: () => void;
  onPushed: () => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [tier, setTier] = useState<string>(student.skill_tier);
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (name.trim().length < 2) {
      toast.error("Give the project a name first");
      return;
    }
    setSaving(true);
    try {
      await pushProject({
        student_id: student.id,
        name: name.trim(),
        description: description.trim() || undefined,
        tier,
      });
      toast.success(`Pushed "${name.trim()}" to ${student.full_name}`);
      onPushed();
    } catch (e) {
      toast.error("Couldn't push the project", {
        description: e instanceof ApiError ? e.detail : "Unknown error",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Push a project to {student.full_name}</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-2">
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Project name</Label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Autonomous Line-Following Robot"
              autoFocus
            />
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">
              Description (optional)
            </Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              placeholder="A short brief for what this project is about."
              className="resize-none"
            />
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Tier</Label>
            <Select value={tier} onValueChange={setTier}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {TIERS.map((t) => (
                  <SelectItem key={t} value={t}>
                    {TIER_LABEL[t]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={saving}>
            {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Rocket className="w-3.5 h-3.5" />}
            Push project
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
