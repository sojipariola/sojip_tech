"use client";

import { useRef, useState } from "react";
import { Loader2, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { Avatar } from "@/components/shared/Avatar";
import { AccountDetailsCard } from "@/components/profile/AccountDetailsCard";
import { YourDataCard } from "@/components/profile/YourDataCard";
import { useAuthStore } from "@/store/authStore";
import { removeAvatar, uploadAvatar } from "@/lib/profile-api";
import { ApiError } from "@/lib/api-client";

import { Button } from "@/components/ui/button";
const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"];

export default function ProfilePage() {
  const { user, setUser } = useAuthStore();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  // Bust the browser's image cache after a change — the URL itself
  // never changes (it's always the user's own id), so without this
  // the old picture would keep showing until a hard refresh.
  const [cacheBust, setCacheBust] = useState(0);

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin text-terracotta-500" />
      </div>
    );
  }

  function handlePickFile() {
    fileInputRef.current?.click();
  }

  async function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow re-selecting the same file next time
    if (!file) return;

    if (!ALLOWED_TYPES.includes(file.type)) {
      toast.error("Please choose a JPEG, PNG, WebP, or GIF image.");
      return;
    }
    if (file.size > MAX_FILE_BYTES) {
      toast.error("That image is too large", {
        description: "Max 5MB.",
      });
      return;
    }

    setUploading(true);
    try {
      const updated = await uploadAvatar(file);
      setUser(updated);
      setCacheBust((n) => n + 1);
      toast.success("Profile picture updated");
    } catch (err) {
      toast.error("Couldn't upload that image", {
        description: err instanceof ApiError ? err.detail : "Unknown error",
      });
    } finally {
      setUploading(false);
    }
  }

  async function handleRemove() {
    setRemoving(true);
    try {
      const updated = await removeAvatar();
      setUser(updated);
      toast.success("Profile picture removed");
    } catch (err) {
      toast.error("Couldn't remove your picture", {
        description: err instanceof ApiError ? err.detail : "Unknown error",
      });
    } finally {
      setRemoving(false);
    }
  }

  const displayAvatarUrl = user.avatar_url
    ? `${user.avatar_url}?v=${cacheBust}`
    : null;

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-2xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Profile</span>
        </div>
      </header>

      <main className="max-w-2xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Your profile
          </h1>
          <p className="mt-2 text-slate-500">
            Your picture appears wherever your name does — the dashboard,
            peer reviews, teacher notes.
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-8">
          <div className="flex items-center gap-6 mb-8">
            <Avatar name={user.full_name} avatarUrl={displayAvatarUrl} size="lg" />
            <div className="space-y-2">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp,image/gif"
                onChange={handleFileSelected}
                className="hidden"
              />
              <div className="flex items-center gap-2">
                <Button variant="dark"
         onClick={handlePickFile}
         disabled={uploading || removing}
         className="gap-1.5 px-3.5">
                  {uploading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Upload className="w-4 h-4" />
                  )}
                  {user.avatar_url ? "Change photo" : "Upload photo"}
                </Button>
                {user.avatar_url && (
                  <Button variant="outline"
          onClick={handleRemove}
          disabled={uploading || removing}
          className="gap-1.5 px-3.5">
                    {removing ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Trash2 className="w-4 h-4" />
                    )}
                    Remove
                  </Button>
                )}
              </div>
              <p className="text-xs text-slate-400">JPEG, PNG, WebP, or GIF. Max 5MB.</p>
            </div>
          </div>

          <div className="border-t border-slate-100 pt-6 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Name</span>
              <span className="text-sm font-medium text-slate-900">{user.full_name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Email</span>
              <span className="text-sm font-medium text-slate-900">{user.email}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Role</span>
              <span className="text-sm font-medium text-slate-900 capitalize">{user.role}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Skill tier</span>
              <span className="text-sm font-medium text-slate-900 capitalize">{user.skill_tier}</span>
            </div>
          </div>
        </div>

        <AccountDetailsCard />
        <YourDataCard />
      </main>
    </div>
  );
}
