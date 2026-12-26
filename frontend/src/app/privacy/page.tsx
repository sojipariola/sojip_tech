import type { Metadata } from "next";
import Link from "next/link";

import { LegalDocument, List, Section } from "@/components/legal/LegalDocument";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Privacy Policy — SOJIP",
  description: "What SOJIP collects, why, who can see it, and how to see or delete your data.",
};

export default function PrivacyPage() {
  return (
    <LegalDocument
      title="Privacy Policy"
      intro="SOJIP helps people turn an idea into deployed code, usually as part of a school or organisation. This page explains what information we hold about you, who can see it, and how you can see it, take a copy, or have it deleted."
    >
      <Section title="Who is responsible for your information">
        <p>
          <strong>{LEGAL.entityName}</strong> ({LEGAL.postalAddress}) runs SOJIP. Questions about
          your information: <strong>{LEGAL.privacyEmail}</strong>.
        </p>
        <p>
          If you signed up on your own, we decide how your information is used. If your school or
          organisation gave you an account, <em>they</em> decide why and how your information is
          used and we handle it on their behalf and on their instructions. Your school or
          organisation can tell you who to speak to.
        </p>
      </Section>

      <Section title="What we collect">
        <List>
          <li>
            <strong>Your account:</strong> your name, email address, a password (stored only as a
            one-way scrambled value &mdash; we can never read it), your role (student, teacher,
            innovator or admin), your experience level, your institution, an optional profile
            picture, and, if you registered yourself, when you accepted these terms.
          </li>
          <li>
            <strong>Your work:</strong> the projects you create and everything you write in them
            &mdash; idea canvases, plans, system diagrams, notes, generated project files &mdash;
            plus comments and feedback, peer reviews you write or receive, and your scores in
            learning games.
          </li>
          <li>
            <strong>GitHub, only if you connect it:</strong> your GitHub username and an access
            token, which we store encrypted. GitHub asks you to approve broad access (your
            repositories and workflows). We use it only for what you ask SOJIP to do &mdash; reading
            repository details and commits and saving files you choose to push. Only connect it if
            you are comfortable with that, and you can disconnect at any time (see below).
          </li>
          <li>
            <strong>Security and operations:</strong> your internet address and basic request
            details appear in server logs and are used to limit repeated sign-in attempts. The
            counters used for that are stored as one-way scrambled values, and expire within
            hours. Logs are kept only briefly.
          </li>
          <li>
            <strong>Administrative records:</strong> a log of administrative actions (for example, an
            administrator changing someone&rsquo;s role, or resetting access). It records what
            changed, never passwords or the content of your work.
          </li>
        </List>
        <p>
          We do <strong>not</strong> collect your date of birth, home address, phone number or
          government ID, and we do not use advertising or analytics trackers.
        </p>
      </Section>

      <Section title="Cookies and similar technology">
        <p>
          SOJIP sets no cookies. To keep you signed in it stores one item in your browser&rsquo;s
          local storage (your sign-in token); signing out removes it. There are no third-party
          analytics, advertising or social-media scripts on our pages.
        </p>
      </Section>

      <Section title="AI features">
        <p>
          When you use AI-assisted features (such as the AI mentor or idea checks),{" "}
          {LEGAL.aiProvider ? (
            <>
              the text you submit is sent to Claude, an AI model provided by {LEGAL.aiProvider},
              which processes it on our behalf to produce the feedback and returns it to us.{" "}
              {LEGAL.aiProvider} does not use that text to train its models. Only the text needed
              for the check is sent, not your name or email address.
            </>
          ) : (
            <>
              the text you submit is processed by an open-source AI model that runs on our own
              servers. It is not sent to an outside AI company, and it is not used to train any
              model.
            </>
          )}{" "}
          Please don&rsquo;t put sensitive personal information about yourself or others into
          project text.
        </p>
      </Section>

      <Section title="Who can see what">
        <List>
          <li>
            <strong>You</strong> see your own projects. Other students <em>do not</em> see them,
            with one exception: to review a classmate&rsquo;s idea, students are shown that
            classmate&rsquo;s <em>Idea-phase canvas</em> and nothing else about their project.
          </li>
          <li>
            <strong>Teachers and administrators at your institution</strong> can see the projects
            and progress of the people in it, and administrators manage accounts and roles.
          </li>
          <li>
            <strong>{LEGAL.product} staff</strong> can see account details (who has an account, in
            which institution, on which plan) so that we can run the service and help people. Our
            administration tools do not show the content of your projects. People with direct
            access to our servers could technically read stored content, so we limit who has that
            access and use it only to keep the service running or to help with a problem you have
            asked us about.
          </li>
          <li>
            <strong>Service providers</strong> who help us run SOJIP: hosting ({LEGAL.hostingProvider})
            and email delivery ({LEGAL.emailProvider}, which sees your email address and the
            password-reset messages we send)
            {LEGAL.aiProvider
              ? `, and AI feedback (${LEGAL.aiProvider}, which receives the project text you ask the AI mentor to check)`
              : ""}
            . If you connect GitHub, GitHub receives what you ask us to send it.
          </li>
        </List>
        <p>We do not sell your information and we do not use it for advertising.</p>
      </Section>

      <Section title="Young people">
        <p>
          SOJIP is used in schools and by learners under 18. You can sign up on your own only if
          you are at least {LEGAL.minAge}. Younger learners can use SOJIP only through a school or
          organisation that has set up their account and is responsible for having any permission
          it needs from parents or guardians. We collect only what is needed to run the service
          (see above) and never use anyone&rsquo;s information for advertising or profiling.
        </p>
        <p>
          A parent or guardian who has a question about a child&rsquo;s account can contact the
          child&rsquo;s school or organisation, or us at {LEGAL.privacyEmail}.
        </p>
      </Section>

      <Section title="How long we keep it">
        <List>
          <li>
            <strong>While your account exists,</strong> we keep your account and work so you can
            use them.
          </li>
          <li>
            <strong>When you delete your account,</strong> your account, projects, scores and reviews
            you wrote are deleted right away, your profile picture is removed, and we ask GitHub to
            revoke the access you gave us. Your name and email are also removed from our
            administrative records, which keep only the fact that something happened.
          </li>
          <li>
            <strong>Backups.</strong> We keep database backups for
            {" "}{LEGAL.backupRetentionDays} days. Deleted information disappears from them as they
            expire, so a copy can remain for up to {LEGAL.backupRetentionDays} days after deletion.
          </li>
          <li>
            <strong>If an institution stops using SOJIP,</strong> everything belonging to it and its
            people is deleted.
          </li>
        </List>
      </Section>

      <Section title="Your rights">
        <p>You can:</p>
        <List>
          <li>
            <strong>See and take a copy of your information</strong> &mdash; open{" "}
            <Link href="/profile" className="text-terracotta-600 underline">your profile</Link>{" "}
            and choose <em>Download my data</em>. You get a file you can keep or move elsewhere.
          </li>
          <li>
            <strong>Delete your account</strong> &mdash; the same page has <em>Delete my
            account</em>. Deleting removes your projects, and the peer reviews you wrote, so other
            people will no longer see them. Your institution&rsquo;s administrator can also delete
            an account on request.
          </li>
          <li>
            <strong>Disconnect GitHub</strong> at any time from your GitHub settings page in
            SOJIP; we clear our stored token and ask GitHub to revoke it. (You can also revoke it
            yourself at github.com/settings/applications.)
          </li>
          <li>
            <strong>Correct your details</strong> &mdash; change your name, and your sign-in email,
            from{" "}
            <Link href="/profile" className="text-terracotta-600 underline">your profile</Link>.
            An email change is confirmed by a link we send to the new address, and we tell the old
            address it happened. Your institution&rsquo;s administrator can also correct details for
            people in it.
          </li>
          <li>
            <strong>Ask us to restrict or stop using</strong> information, or object to how it is
            used, by contacting {LEGAL.privacyEmail}.
          </li>
          <li>
            <strong>Complain</strong> to {LEGAL.regulator} if you think we have handled your
            information wrongly. We would like the chance to put it right first.
          </li>
        </List>
      </Section>

      <Section title="How we protect it">
        <p>
          Connections to SOJIP are encrypted; passwords are stored only as one-way scrambled values;
          stored GitHub tokens are encrypted; each institution&rsquo;s information is kept separate
          from others&rsquo;; repeated sign-in guessing is blocked; and administrative actions are
          recorded. No system is perfectly secure. If something goes wrong that puts your
          information at risk, we will tell the people affected and the relevant authorities as the
          law requires.
        </p>
      </Section>

      <Section title="Where your information is handled">
        <p>
          Our servers are with {LEGAL.hostingProvider}.
          {LEGAL.aiProvider
            ? ` AI feedback is produced by ${LEGAL.aiProvider}, which may process it in the United States.`
            : ""}{" "}
          If information is
          processed outside the country you live in, we make sure it is protected to the standard
          the law requires.
        </p>
      </Section>

      <Section title="Changes to this policy">
        <p>
          If we change this policy in a way that matters, we will update the version date above
          and tell you in SOJIP or by email before it takes effect.
        </p>
      </Section>

      <Section title="Contact">
        <p>
          {LEGAL.entityName}, {LEGAL.postalAddress} &middot; {LEGAL.privacyEmail}
        </p>
      </Section>
    </LegalDocument>
  );
}
