/**
 * The ONE definition of how a form control looks. Input, Textarea, NativeSelect
 * and the Radix SelectTrigger all build on this, so restyling every field in the
 * app is a change to this file.
 *
 * 16px text on small screens (`text-base`) is deliberate: iOS zooms the page when
 * a field with smaller text gains focus.
 */
export const fieldBase =
  "w-full rounded-lg border border-input bg-white text-slate-900 " +
  "placeholder:text-slate-400 transition " +
  "focus:outline-none focus:ring-2 focus:ring-ring/40 focus:border-ring " +
  "disabled:cursor-not-allowed disabled:opacity-50 " +
  "aria-[invalid=true]:border-red-400 aria-[invalid=true]:focus:ring-red-400/40 aria-[invalid=true]:focus:border-red-500";

export const fieldSize = {
  default: "px-3.5 py-2.5 text-base md:text-sm",
  sm: "px-2.5 py-1.5 text-sm",
} as const;

export type FieldSize = keyof typeof fieldSize;
