import { describe, expect, it } from "vitest";

import { blogPageMeta } from "./blogPageMeta";

/* A Blog page's metadata, from its path and the registry alone — what the screens title the page with, and what a later `<meta>` or prerender step reads. */

describe("blogPageMeta", () => {
  it("describes an article: its title, description, share image, dates, tags and languages", () => {
    expect(blogPageMeta("writing-an-article/guide", "en")).toEqual({
      kind: "article",
      path: "writing-an-article/guide",
      title: "The author guide",
      description: "Where an article's file goes, the frontmatter that describes it, and what it may embed.",
      image: "writing-an-article/guide-cover.png",
      imageAlt: expect.stringMatching(/^An article's file/),
      published: "2026-11-28",
      modified: "2026-11-28",
      tags: ["mdx", "images", "translation"],
      languages: expect.arrayContaining(["en", "he"]),
    });
    // A trial: English only, its own cover, its tags.
    expect(blogPageMeta("agents/08-agent-sdk", "en")).toMatchObject({
      kind: "article", path: "agents/08-agent-sdk", title: expect.stringMatching(/^08 — /), image: "agents/08-agent-sdk--cover.png",
      published: "2026-12-05", tags: expect.arrayContaining(["agents", "haiku"]), languages: ["en"],
    });
  });

  it("is in the page's language: the Hebrew words, the English file where there is no Hebrew one", () => {
    expect(blogPageMeta("writing-an-article/guide", "he")).toMatchObject({
      title: "המדריך לכותבים",
      description: "היכן נמצא קובץ המאמר, ה-frontmatter שמתאר אותו, ומה אפשר להטמיע בו.",
      image: "writing-an-article/guide-cover.png",
      imageAlt: expect.stringMatching(/^קובץ של מאמר/),
    });
    expect(blogPageMeta("agents/08-agent-sdk", "he")).toMatchObject({ title: expect.stringMatching(/^08 — The Agent SDK/), languages: ["en"] });
    expect(blogPageMeta("writing-an-article/a-draft", "he")).toMatchObject({ title: "A draft", languages: ["en"] });
  });

  it("falls back to the summary for a description, and to the folder's image for its own", () => {
    const draft = blogPageMeta("writing-an-article/a-draft", "en");
    expect(draft.description).toBe("What a draft looks like — here in yarn dev, marked; nowhere in the built app.");
    expect(draft.image).toBe("writing-an-article/folder-cover.png");
  });

  it("describes a folder by its name and summary, and the Blog's own index by its description alone", () => {
    expect(blogPageMeta("writing-an-article", "he")).toEqual({
      kind: "folder", path: "writing-an-article", title: "כתיבה", description: "כל מה שצריך כדי לכתוב מאמר.",
      image: "writing-an-article/folder-cover.png", imageAlt: expect.stringMatching(/עיפרון/), languages: expect.arrayContaining(["en", "he"]),
    });
    const root = blogPageMeta("", "en");
    // This site's index is English only.
    expect(root).toMatchObject({ kind: "folder", path: "", languages: ["en"] });
    expect(root.title).toBeUndefined();
    expect(root.description).toMatch(/^Every page of this site/);
  });

  it("describes a series, and the page listing them", () => {
    // This site's series is English only: under Hebrew, its English words.
    expect(blogPageMeta("series/all-the-trials", "he")).toEqual({
      kind: "series", path: "series/all-the-trials", title: "All the trials, in order",
      description: "Every trial from the first sign-in to a session driven by hand, in the order they ran: each one builds on those before it.",
      image: "series/all-the-trials.png", imageAlt: expect.stringMatching(/^The series All the trials/), languages: ["en"],
    });
    expect(blogPageMeta("series", "en")).toMatchObject({ kind: "series", path: "series", title: "Series", description: "The trials as one reading path, in the order they ran." });
  });

  it("describes a tag's page, and the page of them all, in the reader's language", () => {
    expect(blogPageMeta("tags/mdx", "en")).toMatchObject({ kind: "tag", path: "tags/mdx", title: "#mdx", description: "Every article tagged mdx.", languages: ["en", "he"] });
    expect(blogPageMeta("tags", "he")).toMatchObject({ kind: "tag", path: "tags", title: "תגיות", description: "כל הנושאים שהמאמרים מסומנים בהם." });
  });

  it("gives an old address its article's canonical path, and nothing for a missing one", () => {
    expect(blogPageMeta("writing-an-article/draft", "en")).toEqual({ kind: "redirect", path: "writing-an-article/a-draft", title: "A draft", languages: ["en"] });
    expect(blogPageMeta("trials/08-agent-sdk", "en")).toMatchObject({ kind: "redirect", path: "agents/08-agent-sdk", languages: ["en"] });
    expect(blogPageMeta("nowhere", "en")).toEqual({ kind: "missing", path: "nowhere", languages: [] });
  });
});
