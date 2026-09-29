"use client";

import { useCallback, useEffect, useState } from "react";
import { ScrollText, Shield } from "lucide-react";

import { AuditLog } from "@/components/admin/AuditLog";
import { HeaderBrand } from "@/components/shared/HeaderBrand";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { fetchPlatformAudit } from "@/lib/audit-api";
import { TenantOverview, listTenants } from "@/lib/platform-api";
import { useAuthStore } from "@/store/authStore";

// Radix Select can't use an empty string as a value, so "all" stands in.
const ALL = "all";

export default function PlatformAuditPage() {
  const { user } = useAuthStore();
  const [tenants, setTenants] = useState<TenantOverview[]>([]);
  const [tenantId, setTenantId] = useState<string>(ALL);

  useEffect(() => {
    if (user?.is_platform_admin) listTenants().then(setTenants).catch(() => setTenants([]));
  }, [user]);

  const load = useCallback(
    (before?: string) =>
      fetchPlatformAudit({ tenantId: tenantId === ALL ? undefined : tenantId, before }),
    [tenantId]
  );

  if (!user?.is_platform_admin) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-offwhite">
        <div className="text-center max-w-md">
          <Shield className="w-8 h-8 text-slate-300 mx-auto mb-3" />
          <p className="text-slate-600">Only platform administrators can open this page.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand backHref="/platform" backLabel="Institutions" />
          <span className="text-sm text-slate-500">Activity log</span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-12">
        <div className="flex items-start justify-between gap-4 mb-8 flex-wrap">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
              <ScrollText className="w-7 h-7 text-terracotta-500" />
              Activity log
            </h1>
            <p className="mt-2 text-slate-500 max-w-xl">
              Who did what, newest first. Records administrative actions
              only &mdash; never passwords, reset links, or anyone&rsquo;s work.
            </p>
          </div>
          <Select value={tenantId} onValueChange={setTenantId}>
            <SelectTrigger className="w-[230px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All institutions</SelectItem>
              {tenants.map((t) => (
                <SelectItem key={t.id} value={t.id}>
                  {t.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl px-5 py-2">
          <AuditLog load={load} showInstitution resetKey={tenantId} />
        </div>
      </main>
    </div>
  );
}
