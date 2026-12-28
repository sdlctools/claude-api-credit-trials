import { describe, expect, it } from "vitest";
import type { UIMatch } from "react-router";

import { blogImageUrl, blogRouteMeta } from "./blogRouteMeta";

/* The Blog route's `handle.meta`: `blogPageMeta` as the shell's head reads it. */

const at = (pathname: string) => ({ id: "blog", pathname, params: {}, loaderData: undefined, handle: undefined }) as UIMatch;

describe("blogRouteMeta", () => {
  it("describes an article, its share image as the published file's URL", () => {
    expect(blogRouteMeta(at("/blog/writing-an-article/guide"), "en")).toEqual({
      title: "The author guide",
      description: "Where an article's file goes, the frontmatter that describes it, and what it may embed.",
      kind: "article",
      published: "2026-11-28",
      modified: "2026-11-28",
      tags: ["mdx", "images", "translation"],
      languages: expect.arrayContaining(["en", "he"]),
      path: "/blog/writing-an-article/guide",
      image: blogImageUrl("writing-an-article/guide-cover.png"),
      imageAlt: expect.stringMatching(/^An article's file/),
    });
    expect(blogImageUrl("writing-an-article/guide-cover.png")).toMatch(/guide-cover\.png/);
    expect(blogRouteMeta(at("/blog/agents/08-agent-sdk"), "en")).toMatchObject({
      kind: "article", path: "/blog/agents/08-agent-sdk", languages: ["en"], image: blogImageUrl("agents/08-agent-sdk--cover.png"),
    });
    expect(blogImageUrl("agents/08-agent-sdk--cover.png")).toMatch(/08-agent-sdk--cover\.png/);
  });

  it("describes a folder and the Blog's index as websites, with a trailing slash tolerated", () => {
    expect(blogRouteMeta(at("/blog/agents/"), "he")).toMatchObject({ kind: "website", path: "/blog/agents", title: "Agents" });
    expect(blogRouteMeta(at("/blog/writing-an-article/"), "he")).toMatchObject({ kind: "website", path: "/blog/writing-an-article", title: "כתיבה" });
    expect(blogRouteMeta(at("/blog"), "en")).toMatchObject({ kind: "website", path: "/blog", languages: ["en"] });
  });

  it("gives an old address its article's canonical path", () => {
    expect(blogRouteMeta(at("/blog/writing-an-article/draft"), "en")).toMatchObject({ path: "/blog/writing-an-article/a-draft", title: "A draft" });
    expect(blogRouteMeta(at("/blog/trials/08-agent-sdk"), "en")).toMatchObject({ path: "/blog/agents/08-agent-sdk" });
  });

  it("marks an address that names nothing not to index", () => {
    expect(blogRouteMeta(at("/blog/no-such-article"), "en")).toEqual({ index: false });
  });

  it("has no URL for a file that is not beside an article", () => {
    expect(blogImageUrl("nowhere/x.png")).toBeUndefined();
  });
});
