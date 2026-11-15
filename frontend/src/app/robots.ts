import type { MetadataRoute } from "next";

const SITE_URL = "https://sojip.com";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: [
        "/dashboard",
        "/projects/",
        "/settings/",
        "/games/",
        "/resources",
        "/project-ideas",
        "/preview/",
      ],
    },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
