import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const jetbrainsMono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains", display: "swap" });

// The public origin, taken from the API address the build was given
// (https://<domain>/api/v1), so the canonical URL follows wherever it's deployed.
const SITE_URL = (() => {
  try {
    return new URL(process.env.NEXT_PUBLIC_API_URL || "").origin;
  } catch {
    return "https://studio.sojip.tech";
  }
})();
const SITE_NAME = "SOJIP";
const SITE_DESCRIPTION =
  "SOJIP is a phase-gated project workspace that turns abstract ideas into " +
  "deployable software through seven disciplined phases — Idea, Plan, " +
  "Blueprint, Scaffold, Development, Deployment, Maintenance — with an AI " +
  "Mentor, peer validation, and teacher-guided review at every gate.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: `${SITE_NAME} — From Idea to Deployed Code, Guided at Every Step`,
    template: `%s | ${SITE_NAME}`,
  },
  description: SITE_DESCRIPTION,
  keywords: [
    "SOJIP", "project-based learning", "software engineering education",
    "phase-gated development", "AI mentor", "coding bootcamp platform",
    "student software projects", "teach software engineering",
  ],
  authors: [{ name: SITE_NAME }],
  alternates: { canonical: "/" },
  robots: { index: true, follow: true },
  openGraph: {
    type: "website",
    url: SITE_URL,
    siteName: SITE_NAME,
    title: `${SITE_NAME} — From Idea to Deployed Code, Guided at Every Step`,
    description: SITE_DESCRIPTION,
    images: [{ url: "/opengraph-image", width: 1200, height: 630, alt: SITE_NAME }],
  },
  twitter: {
    card: "summary_large_image",
    title: `${SITE_NAME} — From Idea to Deployed Code, Guided at Every Step`,
    description: SITE_DESCRIPTION,
    images: ["/opengraph-image"],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
