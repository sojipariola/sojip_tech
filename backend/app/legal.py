"""Which version of the Terms of Service / Privacy Policy is current.

Bump this whenever either document changes in a way people should re-accept;
it must match `effectiveDate` in frontend/src/lib/legal.ts (a test enforces
that). It is recorded against each account at registration, so if consent is
ever questioned there is evidence of what was accepted and when.
"""
TERMS_VERSION = "2026-09-28"
