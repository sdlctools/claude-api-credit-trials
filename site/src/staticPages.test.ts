import { describe, expect, it } from "vitest";
import { matchRoutes } from "react-router";

import { appRoutes } from "./routes";
import { STATIC_PAGE_SOURCES, staticPagePaths } from "./staticPages";
import { blogRedirects, blogStaticPaths } from "./views/blog/blogStaticPages";

/* The one list of pages a static build writes (`yarn build:static`, `.claude/rules/static-pages.md`). */

describe("staticPagePaths", () => {
  it("lists the front page and every published Blog page, each once", () => {
    const paths = staticPagePaths();
    expect(paths[0]).toBe("/");
    expect(paths).toEqual(expect.arrayContaining(["/blog", "/blog/agents", "/blog/writing-an-article", "/blog/series", "/blog/series/all-the-trials", "/blog/tags", "/blog/tags/mdx", "/blog/tags/haiku", "/blog/agents/08-agent-sdk", "/blog/writing-an-article/guide"]));
    expect(new Set(paths).size).toBe(paths.length);
    expect(STATIC_PAGE_SOURCES.length).toBeGreaterThanOrEqual(2);
  });

  it("leaves a draft out, even where the manifest lists it (dev, tests)", () => {
    expect(blogStaticPaths()).not.toContain("/blog/writing-an-article/a-draft");
    // The moved articles' old addresses (each trial's under `trials/`); the draft's is not among them.
    const redirects = blogRedirects();
    expect(redirects).toContainEqual({ from: "/blog/trials/08-agent-sdk", to: "/blog/agents/08-agent-sdk" });
    expect(redirects).toContainEqual({ from: "/blog/trials/00-initial-research", to: "/blog/getting-set-up/00-initial-research" });
    expect(redirects.map(({ from }) => from)).not.toContain("/blog/writing-an-article/draft");
    expect(redirects.every(({ from }) => from.startsWith("/blog/trials/")), "only the trials moved").toBe(true);
  });

  it("names only pages a route answers — never the not-found screen — unprefixed and with no trailing slash", () => {
    for (const path of staticPagePaths()) {
      expect(path, path).toMatch(/^\/(?:[a-z0-9-]+(?:\/[a-z0-9-]+)*)?$/);
      const matches = matchRoutes(appRoutes, path) ?? [];
      expect(matches.at(-1)?.route.path, path).not.toBe("*");
    }
  });
});
