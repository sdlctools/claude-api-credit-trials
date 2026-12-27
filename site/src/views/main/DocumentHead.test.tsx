import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";

import i18n from "../../i18n";
import { renderApp } from "../../test/renderApp";
import en from "../../locales/en";
import he from "../../locales/he";
import { supportedLanguages } from "../../languages";
import { OG_LOCALES } from "./documentHead";

/*
  The document's head, as the shell renders it (`DocumentHead.tsx`, React 19
  hoisting each tag into `<head>`): what every page gets, what a route's
  `handle.meta` adds (the Blog's), in both languages, with and without the
  site's address (`VITE_SITE_URL`).
*/

vi.mock("mermaid", () => ({
  default: { initialize: vi.fn(), parse: vi.fn(async () => ({})), render: vi.fn(async () => ({ svg: "<svg></svg>" })) },
}));

const content = (selector: string): string | null | undefined => document.head.querySelector<HTMLMetaElement>(selector)?.content;
const all = (selector: string): string[] => [...document.head.querySelectorAll<HTMLMetaElement>(selector)].map((tag) => tag.content);
const hrefs = (selector: string) =>
  [...document.head.querySelectorAll<HTMLLinkElement>(selector)].map((link) => [link.hreflang || null, link.getAttribute("href")]);

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("the document's head", () => {
  it("gives a screen with nothing of its own the app's description, the site's share image words, and its name", async () => {
    renderApp("/settings/appearance");
    await waitFor(() => expect(document.title).toBe("Appearance — Settings — Claude API credit trials"));
    expect(document.head.querySelectorAll("title")).toHaveLength(1);
    expect(content('meta[name="description"]')).toBe(en.app.description);
    expect(content('meta[property="og:type"]')).toBe("website");
    expect(content('meta[property="og:title"]')).toBe("Appearance");
    expect(content('meta[property="og:site_name"]')).toBe("Claude API credit trials");
    expect(content('meta[property="og:locale"]')).toBe("en_US");
    expect(all('meta[property="og:locale:alternate"]')).toEqual(supportedLanguages.filter((language) => language !== "en").map((language) => OG_LOCALES[language]));
    expect(all('meta[property="og:locale:alternate"]')).toContain("he_IL");
    expect(content('meta[name="twitter:card"]')).toBe("summary");
    // No site address in the tests: nothing absolute.
    expect(document.head.querySelector('link[rel="canonical"]')).toBeNull();
    expect(document.head.querySelector('meta[property="og:image"]')).toBeNull();
  });

  it("names the site on the front page", async () => {
    renderApp("/");
    await waitFor(() => expect(content('meta[property="og:title"]')).toBe("Claude API credit trials"));
  });

  it("with VITE_SITE_URL, writes the canonical, the alternates and the site's share image, absolute", async () => {
    vi.stubEnv("VITE_SITE_URL", "https://example.org");
    renderApp("/settings/appearance");
    await waitFor(() => expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe("https://example.org/settings/appearance/"));
    expect(hrefs('link[rel="alternate"]')).toEqual([
      ...supportedLanguages.map((language) => [language, `https://example.org${language === "en" ? "" : `/${language}`}/settings/appearance/`]),
      ["x-default", "https://example.org/settings/appearance/"],
    ]);
    expect(hrefs('link[rel="alternate"]')).toContainEqual(["he", "https://example.org/he/settings/appearance/"]);
    expect(content('meta[property="og:url"]')).toBe("https://example.org/settings/appearance/");
    expect(content('meta[property="og:image"]')).toMatch(/^https:\/\/example\.org\/.*default.*\.png(\?.*)?$/);
    expect(content('meta[property="og:image:alt"]')).toBe(en.app.shareImageAlt);
    expect(content('meta[name="twitter:card"]')).toBe("summary_large_image");
  });

  it("describes a Blog article from its frontmatter: title, description, dates, tags and its own image", async () => {
    vi.stubEnv("VITE_SITE_URL", "https://example.org");
    renderApp("/blog/writing-an-article/mdx-editor");
    await waitFor(() => expect(document.title).toBe("Using the MDX editor — Blog — Claude API credit trials"));
    expect(content('meta[name="description"]')).toBe("A walkthrough of the MDX editor — the articles on disk, the source beside its live preview, the frontmatter as a form, components and images by form, and saving into the repository.");
    expect(content('meta[property="og:type"]')).toBe("article");
    expect(content('meta[property="og:title"]')).toBe("Using the MDX editor");
    expect(content('meta[property="article:published_time"]')).toBe("2026-12-09");
    expect(all('meta[property="article:tag"]')).toEqual(["editor", "mdx", "guide"]);
    expect(content('meta[property="og:image"]')).toMatch(/^https:\/\/example\.org\/.*mdx-editor-editor.*\.png(\?.*)?$/);
    expect(content('meta[property="og:image:alt"]')).toMatch(/^The MDX editor — an article's MDX source/);
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe("https://example.org/blog/writing-an-article/mdx-editor/");
  });

  it("describes it in Hebrew: the Hebrew words, the Hebrew page's canonical, Hebrew's locale", async () => {
    vi.stubEnv("VITE_SITE_URL", "https://example.org");
    await i18n.changeLanguage("he");
    renderApp("/blog/writing-an-article/mdx-editor");
    await waitFor(() => expect(document.title).toBe("שימוש בעורך ה-MDX — בלוג — Claude API credit trials"));
    expect(content('meta[name="description"]')).toBe("סיור בעורך ה-MDX — המאמרים שעל הדיסק, המקור לצד תצוגה מקדימה חיה, ה-frontmatter כטופס, רכיבים ותמונות דרך טפסים, ושמירה אל המאגר.");
    expect(content('meta[property="og:site_name"]')).toBe(he.app.brandText);
    expect(content('meta[property="og:locale"]')).toBe("he_IL");
    expect(content('meta[property="og:image:alt"]')).toMatch(/^עורך ה-MDX/);
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe("https://example.org/he/blog/writing-an-article/mdx-editor/");
  });

  it("gives a Hebrew screen the app's Hebrew description", async () => {
    await i18n.changeLanguage("he");
    renderApp("/settings/appearance");
    await waitFor(() => expect(content('meta[name="description"]')).toBe(he.app.description));
  });

  it("points a page not written in Hebrew at its English one, with no alternates", async () => {
    vi.stubEnv("VITE_SITE_URL", "https://example.org");
    await i18n.changeLanguage("he");
    renderApp("/blog/writing-an-article/a-draft");
    expect(await screen.findByRole("heading", { level: 1, name: "A draft" })).toBeInTheDocument();
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toBe("https://example.org/blog/writing-an-article/a-draft/");
    expect(document.head.querySelectorAll('link[rel="alternate"]')).toHaveLength(0);
  });

  it.each(["/no-such-page", "/blog/no-such-article"])("marks %s, which names nothing, not to index", async (path) => {
    vi.stubEnv("VITE_SITE_URL", "https://example.org");
    renderApp(path);
    await waitFor(() => expect(content('meta[name="robots"]')).toBe("noindex"));
    expect(document.head.querySelector('link[rel="canonical"]')).toBeNull();
  });
});
