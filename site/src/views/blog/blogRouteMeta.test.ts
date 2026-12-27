import { describe, expect, it } from "vitest";
import type { UIMatch } from "react-router";

import { blogImageUrl, blogRouteMeta } from "./blogRouteMeta";

/* The Blog route's `handle.meta`: `blogPageMeta` as the shell's head reads it. */

const at = (pathname: string) => ({ id: "blog", pathname, params: {}, loaderData: undefined, handle: undefined }) as UIMatch;

describe("blogRouteMeta", () => {
  it("describes an article, its share image as the published file's URL", () => {
    expect(blogRouteMeta(at("/blog/writing-an-article/mdx-editor"), "en")).toEqual({
      title: "Using the MDX editor",
      description: "A walkthrough of the MDX editor — the articles on disk, the source beside its live preview, the frontmatter as a form, components and images by form, and saving into the repository.",
      kind: "article",
      published: "2026-12-09",
      modified: "2026-12-09",
      tags: ["editor", "mdx", "guide"],
      languages: expect.arrayContaining(["en", "he"]),
      path: "/blog/writing-an-article/mdx-editor",
      image: blogImageUrl("writing-an-article/mdx-editor-editor.png"),
      imageAlt: expect.stringMatching(/^The MDX editor — an article's MDX source/),
    });
    expect(blogImageUrl("writing-an-article/mdx-editor-editor.png")).toMatch(/mdx-editor-editor.*\.png/);
  });

  it("describes a folder and the Blog's index as websites, with a trailing slash tolerated", () => {
    expect(blogRouteMeta(at("/blog/writing-an-article/"), "he")).toMatchObject({ kind: "website", path: "/blog/writing-an-article", title: "כתיבת מאמר" });
    expect(blogRouteMeta(at("/blog/trials/"), "he")).toMatchObject({ kind: "website", path: "/blog/trials", title: "Trials" });
    expect(blogRouteMeta(at("/blog"), "en")).toMatchObject({ kind: "website", path: "/blog", languages: ["en"] });
  });

  it("gives an old address its article's canonical path", () => {
    expect(blogRouteMeta(at("/blog/writing-an-article/draft"), "en")).toMatchObject({ path: "/blog/writing-an-article/a-draft", title: "A draft" });
  });

  it("marks an address that names nothing not to index", () => {
    expect(blogRouteMeta(at("/blog/no-such-article"), "en")).toEqual({ index: false });
  });

  it("has no URL for a file that is not beside an article", () => {
    expect(blogImageUrl("nowhere/x.png")).toBeUndefined();
  });
});
