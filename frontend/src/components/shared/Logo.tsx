import clsx from "clsx";

/**
 * The SOJIP icon mark alone — same design as app/icon.png and the
 * favicon, but inline SVG here so it renders crisply at any size
 * without an extra image request, and can inherit currentColor
 * contexts if ever needed.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={clsx("shrink-0", className)}
      aria-hidden="true"
    >
      <rect x="2" y="2" width="60" height="60" rx="15" fill="#a84a2e" />
      <path
        d="M 39 16.5
           C 27.5 16.5, 20 20.8, 20 27
           C 20 34.5, 44 31, 44 39.5
           C 44 46.5, 35.5 50, 24 47.5"
        fill="none"
        stroke="#ffffff"
        strokeWidth="7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="24" cy="47.5" r="3.8" fill="#ffffff" />
    </svg>
  );
}

/**
 * The full lockup — icon + "SOJIP." wordmark, matching the terracotta
 * period treatment already established across the site. Use this
 * wherever the old plain-text wordmark used to appear.
 */
export function Logo({
  className,
  markClassName = "w-7 h-7",
  textClassName = "text-2xl",
}: {
  className?: string;
  markClassName?: string;
  textClassName?: string;
}) {
  return (
    <span className={clsx("inline-flex items-center gap-2", className)}>
      <LogoMark className={markClassName} />
      <span className={clsx("font-bold tracking-tight", textClassName)}>
        SOJIP<span className="text-terracotta-500">.</span>
      </span>
    </span>
  );
}
