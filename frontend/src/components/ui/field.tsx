import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * The label / hint / error wrapper shared by every form control, and the aria
 * wiring that makes it accessible: the label is bound to the control, and the
 * error/hint text is announced with it (aria-describedby) rather than merely
 * appearing next to it.
 */
export interface FieldProps {
  label?: string;
  error?: string;
  hint?: string;
}

/** Ids for the control and its messages, stable across renders. */
export function useFieldIds(id?: string, name?: string) {
  const generated = React.useId();
  const controlId = id || name || generated;
  return { controlId, hintId: `${controlId}-hint`, errorId: `${controlId}-error` };
}

export function describedBy(
  ids: { hintId: string; errorId: string },
  { error, hint }: FieldProps,
  existing?: string
) {
  return [existing, error ? ids.errorId : hint ? ids.hintId : undefined].filter(Boolean).join(" ") || undefined;
}

export function FieldShell({
  controlId,
  hintId,
  errorId,
  label,
  error,
  hint,
  className,
  children,
}: FieldProps & {
  controlId: string;
  hintId: string;
  errorId: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && (
        <label htmlFor={controlId} className="block text-sm font-medium text-slate-700">
          {label}
        </label>
      )}
      {children}
      {error ? (
        <p id={errorId} role="alert" className="text-sm text-red-600">
          {error}
        </p>
      ) : hint ? (
        <p id={hintId} className="text-sm text-slate-500">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
