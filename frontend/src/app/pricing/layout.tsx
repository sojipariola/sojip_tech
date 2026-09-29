import type { Metadata } from "next";

import { SiteFooter } from "@/components/legal/SiteFooter";

export const metadata: Metadata = {
  title: "Pricing",
  description:
    "SOJIP plans for individual students, serious builders, and whole " +
    "schools or companies running cohorts — from a free tier to " +
    "unlimited projects and deployments.",
  alternates: { canonical: "/pricing" },
};

export default function PricingLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      {children}
      <SiteFooter />
    </>
  );
}
