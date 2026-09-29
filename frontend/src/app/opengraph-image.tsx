import { ImageResponse } from "next/og";

export const runtime = "edge";
export const alt = "SOJIP — From Idea to Deployed Code, Guided at Every Step";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// NOTE: keep text to characters the default OG font actually contains —
// an arrow (→) renders as an empty box here. Middle dots are safe.
export default async function OgImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "flex-start",
          backgroundColor: "#FFFFFF",
          backgroundImage:
            "linear-gradient(135deg, #FFFFFF 0%, #FDF1EC 100%)",
          padding: "80px",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            marginBottom: 32,
          }}
        >
          {/* Same mark as app/icon.png and components/shared/Logo.tsx */}
          <svg width="88" height="88" viewBox="0 0 64 64">
            <rect x="2" y="2" width="60" height="60" rx="15" fill="#a84a2e" />
            <path
              d="M 39 16.5 C 27.5 16.5, 20 20.8, 20 27 C 20 34.5, 44 31, 44 39.5 C 44 46.5, 35.5 50, 24 47.5"
              fill="none"
              stroke="#ffffff"
              strokeWidth="7"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <circle cx="24" cy="47.5" r="3.8" fill="#ffffff" />
          </svg>
          <div
            style={{
              display: "flex",
              fontSize: 64,
              fontWeight: 700,
              color: "#0F172A",
              marginLeft: 24,
            }}
          >
            SOJIP
            <span style={{ color: "#c85a3a" }}>.</span>
          </div>
        </div>
        <div
          style={{
            display: "flex",
            fontSize: 40,
            fontWeight: 700,
            color: "#0F172A",
            lineHeight: 1.15,
            maxWidth: 900,
          }}
        >
          From idea to code,
        </div>
        <div
          style={{
            display: "flex",
            fontSize: 40,
            fontWeight: 700,
            color: "#c85a3a",
            lineHeight: 1.15,
            marginBottom: 32,
          }}
        >
          guided at every step.
        </div>
        <div
          style={{
            display: "flex",
            fontSize: 24,
            color: "#475569",
            maxWidth: 1040,
          }}
        >
          Idea · Plan · Blueprint · Scaffold · Development · Deployment · Maintenance
        </div>
      </div>
    ),
    { ...size }
  );
}
