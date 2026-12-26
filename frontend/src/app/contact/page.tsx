import type { Metadata } from "next";
import Link from "next/link";

import { LegalDocument, Section } from "@/components/legal/LegalDocument";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Contact — SOJIP",
  description: "How to reach the SOJIP team.",
};

export default function ContactPage() {
  return (
    <LegalDocument title="Contact us">
      <Section title="General questions, plans for your school or organisation">
        <p>
          Email <strong>{LEGAL.contactEmail}</strong>. Tell us who you are and which institution
          you belong to, if any, and we will get back to you.
        </p>
      </Section>
      <Section title="Your personal information">
        <p>
          To ask about, correct or delete your information, email{" "}
          <strong>{LEGAL.privacyEmail}</strong>. You can also do most of this yourself from{" "}
          <Link href="/profile" className="text-terracotta-600 underline">your profile</Link>:
          download your data, or delete your account. See the{" "}
          <Link href="/privacy" className="text-terracotta-600 underline">Privacy Policy</Link>.
        </p>
      </Section>
      <Section title="Reporting a security problem">
        <p>
          If you think you have found a weakness in SOJIP, please email{" "}
          <strong>{LEGAL.contactEmail}</strong> with the subject &ldquo;Security&rdquo; and as much
          detail as you can. Please don&rsquo;t access other people&rsquo;s information while
          investigating.
        </p>
      </Section>
      <Section title="Post">
        <p>
          {LEGAL.entityName}
          <br />
          {LEGAL.postalAddress}
          <br />
          Registered in England and Wales, company number {LEGAL.companyNumber}
        </p>
      </Section>
    </LegalDocument>
  );
}
