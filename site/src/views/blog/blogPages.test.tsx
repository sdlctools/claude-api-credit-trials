import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";

import i18n from "../../i18n";
import { expectNoAxeViolations, PAGE_STRUCTURE_RULES } from "../../test/axe";
import { renderApp } from "../../test/renderApp";

/*
  The Blog's pages, whole: the real routes inside the real shell, in both
  languages — one `h1`, an outline that never skips a level (an article's
  document starts at `##` under the screen's `h1`), and axe's page-structure
  rules. Idea from the chess app's `pageOutline.test.tsx`.
*/

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    parse: vi.fn(async () => ({ diagramType: "flowchart-v2" })),
    render: vi.fn(async () => ({ svg: '<svg data-drawn="yes"></svg>' })),
  },
}));

/** The page's headings, in document order, as `h<level> <name>`. */
const outline = () => screen.getAllByRole("heading").map((heading) => `h${heading.tagName.slice(1)} ${heading.textContent?.trim()}`);

/** Every step deeper than one level below the heading before it (h1 → h3 skips). */
const skips = (levels: readonly number[]) =>
  levels.flatMap((level, index) => (index > 0 && level > levels[index - 1] + 1 ? [`h${levels[index - 1]} → h${level}`] : []));

describe("the Blog's pages, whole", () => {
  it.each([
    ["en", "/blog", "All articles", "New here? Read these in order"],
    ["en", "/blog/agents", "Agents", undefined],
    ["en", "/blog/writing-an-article", "Writing", undefined],
    ["en", "/blog/series", "Series", undefined],
    ["en", "/blog/series/all-the-trials", "All the trials, in order", "In this series"],
    ["en", "/blog/tags", "Tags", "All tags"],
    ["en", "/blog/tags/mdx", "#mdx", "3 articles"],
    ["en", "/blog/tags/haiku", "#haiku", undefined],
    // A trial (generated from its README, English only): its title by number, its first section.
    ["en", "/blog/agents/08-agent-sdk", "08 — The Agent SDK", "Setup"],
    ["en", "/blog/writing-an-article/guide", "The author guide", "1. The file"],
    ["en", "/blog/writing-an-article/mdx-editor", "Using the MDX editor", "1. Start it"],
    ["en", "/blog/writing-an-article/diagrams", "Drawing diagrams", "1. A diagram in an article"],
    ["en", "/blog/writing-an-article/components", "Components gallery", "Callout"],
    ["he", "/blog", "כל המאמרים", "חדשים כאן? קראו לפי הסדר"],
    // This site's own pages have no Hebrew files: their English words, in the Hebrew shell.
    ["he", "/blog/agents", "Agents", undefined],
    ["he", "/blog/writing-an-article", "כתיבה", undefined],
    ["he", "/blog/series", "Series", undefined],
    ["he", "/blog/series/all-the-trials", "All the trials, in order", "בסדרה הזו"],
    ["he", "/blog/tags", "תגיות", "כל התגיות"],
    ["he", "/blog/tags/mdx", "#mdx", "3 מאמרים"],
    ["he", "/blog/agents/08-agent-sdk", "08 — The Agent SDK", "Setup"],
    ["he", "/blog/writing-an-article/guide", "המדריך לכותבים", "1. הקובץ"],
    ["he", "/blog/writing-an-article/mdx-editor", "שימוש בעורך ה-MDX", "1. הפעלה"],
    ["he", "/blog/writing-an-article/diagrams", "ציור תרשימים", "1. תרשים במאמר"],
    ["he", "/blog/writing-an-article/components", "גלריית הרכיבים", "Callout"],
    ["he", "/blog/writing-an-article/a-draft", "A draft", "Not in the build"],
  ] as const)(
    "%s %s has one h1, “%s”, an outline with no skipped level, and passes axe's page rules",
    async (language, path, h1, firstSection) => {
      await i18n.changeLanguage(language);
      renderApp(path);
      await waitFor(() => {
        expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
        expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(h1);
      });
      // An article's document is a lazy chunk: wait for its first section.
      if (firstSection !== undefined) expect(await screen.findByRole("heading", { level: 2, name: firstSection })).toBeInTheDocument();
      expect(screen.getAllByRole("main")).toHaveLength(1);
      const levels = screen.getAllByRole("heading").map((heading) => Number(heading.tagName.slice(1)));
      expect(skips(levels), outline().join("\n")).toEqual([]);
      await expectNoAxeViolations(document.documentElement, { enable: PAGE_STRUCTURE_RULES });
    },
    30000,
  );
});
