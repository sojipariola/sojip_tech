"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

/**
 * Whether accounts live at Sojip Skillpath (single sign-on switched on): then sign-in,
 * passwords, email changes, roles and institutions are all managed there, not here.
 * null while checking.
 */
export function useSkillpathOnly(): boolean | null {
  const [on, setOn] = useState<boolean | null>(null);
  useEffect(() => {
    apiFetch<{ enabled: boolean }>("/auth/skillpath/status")
      .then((s) => setOn(s.enabled))
      .catch(() => setOn(false));
  }, []);
  return on;
}
