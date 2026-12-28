import { describe, expect, it } from "vitest";

import { blogPageMeta } from "./blogPageMeta";

/* A Blog page's metadata, from its path and the registry alone — what the screens title the page with, and what a later `<meta>` or prerender step reads. */

describe("blogPageMeta", () => {
  it("describes an article: its title, description, share image, dates, tags and languages", () => {
    expect(blogPageMeta("writing-an-article/mdx-editor", "en")).toEqual({
      kind: "article",
      path: "writing-an-article/mdx-editor",
      title: "Using the MDX editor",
      description: "A walkthrough of the MDX editor — the articles on disk, the source beside its live preview, the frontmatter as a form, components and images by form, and saving into the repository.",
      image: "writing-an-article/mdx-editor-editor.png",
      imageAlt: expect.stringMatching(/^The MDX editor — an article's MDX source/),
      published: "2026-12-09",
      modified: "2026-12-09",
      tags: ["editor", "mdx", "guide"],
      languages: expect.arrayContaining(["en", "he"]),
    });
  });

  it("is in the page's language: the Hebrew words, the English file where there is no Hebrew one", () => {
    expect(blogPageMeta("writing-an-article/mdx-editor", "he")).toMatchObject({
      title: "שימוש בעורך ה-MDX",
      description: "סיור בעורך ה-MDX — המאמרים שעל הדיסק, המקור לצד תצוגה מקדימה חיה, ה-frontmatter כטופס, רכיבים ותמונות דרך טפסים, ושמירה אל המאגר.",
      image: "writing-an-article/mdx-editor-editor.png",
      imageAlt: expect.stringMatching(/^עורך ה-MDX/),
    });
    expect(blogPageMeta("writing-an-article/a-draft", "he")).toMatchObject({ title: "A draft", languages: ["en"] });
  });

  it("falls back to the summary for a description, and has no image where no level has one", () => {
    const guide = blogPageMeta("writing-an-article/guide", "en");
    expect(guide.description).toBe("Where an article's file goes, the frontmatter that describes it, and what it may embed.");
    expect(guide.image).toBeUndefined();
  });

  it("describes a folder by its name and summary, and the Blog's own index by its description alone", () => {
    expect(blogPageMeta("writing-an-article", "he")).toEqual({
      kind: "folder", path: "writing-an-article", title: "כתיבת מאמר", description: "איך כותבים מאמר, לאנשים ולסוכני קוד.", languages: expect.arrayContaining(["en", "he"]),
    });
    const root = blogPageMeta("", "en");
    // The Blog's index is English only: in English, and its English description under Hebrew too.
    expect(root).toMatchObject({ kind: "folder", path: "", languages: ["en"] });
    expect(root.title).toBeUndefined();
    expect(root.description).toMatch(/^Every page of this site/);
    expect(blogPageMeta("", "he").description).toMatch(/^Every page of this site/);
  });

  it("describes a series, and the page listing them (English only, so English under Hebrew too)", () => {
    expect(blogPageMeta("series/agents", "he")).toMatchObject({
      kind: "series", path: "series/agents", title: "Agents", description: expect.stringMatching(/^Two ways to run an agent on the credit/), languages: ["en"],
    });
    expect(blogPageMeta("series", "en")).toMatchObject({ kind: "series", path: "series", title: "Series", description: expect.stringMatching(/^The trials in five themes/) });
  });

  it("gives an old address its article's canonical path, and nothing for a missing one", () => {
    expect(blogPageMeta("writing-an-article/draft", "en")).toEqual({ kind: "redirect", path: "writing-an-article/a-draft", title: "A draft", languages: ["en"] });
    expect(blogPageMeta("nowhere", "en")).toEqual({ kind: "missing", path: "nowhere", languages: [] });
  });
});
