import type { Metadata } from "next";
import Link from "next/link";

import { LegalDocument, List, Section } from "@/components/legal/LegalDocument";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Terms of Service — SOJIP",
  description: "The rules for using SOJIP.",
};

export default function TermsPage() {
  return (
    <LegalDocument
      title="Terms of Service"
      intro="These are the rules for using SOJIP. By creating an account or using SOJIP you agree to them. If you don't agree, please don't use it."
    >
      <Section title="1. Who can use SOJIP">
        <p>
          You can create an account yourself if you are at least {LEGAL.minAge}. If you are
          younger, you may use SOJIP only through a school or organisation that has set up your
          account and is responsible for having any permission it needs from your parent or
          guardian.
        </p>
        <p>
          If you use SOJIP on behalf of a school or organisation, you confirm you are allowed to
          accept these terms for it.
        </p>
      </Section>

      <Section title="2. Your account">
        <List>
          <li>Give accurate information and keep your password secret. You are responsible for what happens on your account.</li>
          <li>Tell us straight away if you think someone else has got into your account.</li>
          <li>Teacher and administrator accounts are created by an institution&rsquo;s administrator; they can&rsquo;t be chosen at sign-up.</li>
        </List>
      </Section>

      <Section title="3. Your work">
        <p>
          What you create in SOJIP is yours. You give us permission to store it, to process it to
          provide the features you use (including AI-assisted features), and to show it to the
          people it is meant for &mdash; for example the teachers and administrators of your
          institution, and classmates who review your idea canvas. We don&rsquo;t claim ownership,
          and we don&rsquo;t use your work to advertise anything.
        </p>
        <p>You are responsible for having the right to put your content into SOJIP.</p>
      </Section>

      <Section title="4. What you must not do">
        <List>
          <li>Break the law, or use SOJIP to harm, harass, bully or discriminate against anyone.</li>
          <li>Upload content that is illegal, or that sexualises, exploits or endangers children.</li>
          <li>Try to see other people&rsquo;s information, get around the limits between institutions, or interfere with the service &mdash; including attacking it, overloading it, or guessing passwords.</li>
          <li>Use bots or scraping to take content from SOJIP, or resell access to it.</li>
          <li>Put other people&rsquo;s private information into project text.</li>
        </List>
        <p>
          If you tell us about a security weakness in good faith, we will treat it as help, not as a
          breach. Report it at <Link href="/contact" className="text-terracotta-600 underline">Contact</Link>.
        </p>
      </Section>

      <Section title="5. AI features">
        <p>
          AI-assisted features can be wrong, incomplete or out of date. Check what they suggest
          before relying on it, especially for anything about security, money, health or the law.
          They are a study aid, not professional advice.
        </p>
      </Section>

      <Section title="6. GitHub">
        <p>
          If you connect GitHub, you are responsible for your repositories and for following
          GitHub&rsquo;s own terms. You can disconnect at any time. Connecting gives SOJIP the
          access GitHub shows you when you approve it; please read that screen.
        </p>
      </Section>

      <Section title="7. Schools and organisations">
        <p>
          An institution&rsquo;s administrators can create and manage accounts in it, change roles,
          see the work of the people in it, and delete accounts. If you use an account provided by
          your institution, its rules also apply and it is responsible for how it uses your
          information. Any agreement between us and the institution applies in addition to these
          terms.
        </p>
      </Section>

      <Section title="8. Plans and payment">
        <p>Some features depend on your plan.</p>
        <p>{LEGAL.paymentTerms}</p>
      </Section>

      <Section title="9. The service">
        <p>
          We work to keep SOJIP running and your work safe, and we back up our database, but we
          can&rsquo;t promise it will always be available or error-free, and we may change,
          add or remove features. Keep your own copy of anything important &mdash; you can download
          your data from your profile.
        </p>
      </Section>

      <Section title="10. Suspension and ending">
        <List>
          <li>You can stop using SOJIP and delete your account at any time from your profile.</li>
          <li>We may suspend or close an account, or an institution, that breaks these terms or puts others at risk. Where we reasonably can, we will tell you why first.</li>
          <li>Ending an account deletes your data as described in the <Link href="/privacy" className="text-terracotta-600 underline">Privacy Policy</Link>.</li>
        </List>
      </Section>

      <Section title="11. Responsibility">
        <p>{LEGAL.liabilityTerms}</p>
      </Section>

      <Section title="12. Governing law">
        <p>These terms are governed by the law of {LEGAL.governingLaw}.</p>
      </Section>

      <Section title="13. Changes">
        <p>
          If we change these terms in a way that matters, we will update the version date above
          and tell you before it takes effect. Using SOJIP after that means you accept the new
          version.
        </p>
      </Section>

      <Section title="14. Contact">
        <p>
          {LEGAL.entityName} (registered in England and Wales, company number{" "}
          {LEGAL.companyNumber}), {LEGAL.postalAddress} &middot; {LEGAL.contactEmail}
        </p>
      </Section>
    </LegalDocument>
  );
}
