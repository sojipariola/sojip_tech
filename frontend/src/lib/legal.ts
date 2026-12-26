/**
 * The facts the Terms of Service, Privacy Policy and Contact page depend on.
 *
 * Everything in [square brackets] is a PLACEHOLDER you must fill in. While any
 * remain — or while `reviewedByCounsel` is false — every legal page shows a
 * visible "Draft" banner, so an unreviewed document can't go live unnoticed.
 *
 * These documents were drafted from what the software actually does, but they
 * are NOT legal advice and have not been reviewed by a lawyer. Have a
 * qualified solicitor/attorney review them (especially the sections on
 * children, roles, international transfers and liability) before launch.
 */
export const LEGAL = {
  /** Also `TERMS_VERSION` in backend/app/legal.py — a test keeps them equal. */
  effectiveDate: "2026-09-28",

  product: "SOJIP",
  /** The company behind sojip.tech: SOJIP Studio and Sojip Skillpath are its products. */
  entityName: "JP Grace Logistech Limited",
  /** As on the Companies House register (company 17592961). */
  companyNumber: "17592961",
  postalAddress: "66 Paul Street, London, EC2A 4NA, United Kingdom",
  contactEmail: "[CONTACT EMAIL]",
  privacyEmail: "[PRIVACY CONTACT EMAIL]",
  governingLaw: "England and Wales",
  regulator: "the Information Commissioner's Office (ICO), the UK's data protection regulator",
  hostingProvider: "Hostinger",
  emailProvider: "Hostinger",
  /** Who runs the AI mentor and idea checks. Keep in step with AI_BACKEND on the
   *  server: "" while it is a model on our own servers (ollama), "Anthropic" if
   *  AI_BACKEND=anthropic. The privacy policy's wording follows this. */
  aiProvider: "",

  /** Whole passages a lawyer must supply. Replace with real text (no brackets). */
  paymentTerms:
    "[PAYMENT TERMS TO BE COMPLETED BEFORE PAID PLANS ARE OFFERED: prices, billing period, renewal, refunds and cancellation.]",
  liabilityTerms:
    "[LIABILITY AND WARRANTY WORDING TO BE SUPPLIED BY YOUR LAWYER. Nothing here limits any right you have by law that can't be limited.]",

  /** Youngest age at which someone may sign up on their own (not via a school). */
  minAge: 16,
  /** Keep in step with BACKUP_KEEP_DAYS in the deployment. */
  backupRetentionDays: 14,

  /** Set to true ONLY after a lawyer has reviewed both documents. */
  reviewedByCounsel: false,
};

export function unresolvedPlaceholders(): string[] {
  return Object.entries(LEGAL)
    .filter(([, v]) => typeof v === "string" && v.startsWith("["))
    .map(([k]) => k);
}

export function isDraft(): boolean {
  return !LEGAL.reviewedByCounsel || unresolvedPlaceholders().length > 0;
}
