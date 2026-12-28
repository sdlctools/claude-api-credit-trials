import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { evaluate } from "@mdx-js/mdx";
import * as runtime from "react/jsx-runtime";
import remarkGfm from "remark-gfm";

import i18n from "../../i18n";
import AppThemeWithLang from "../../theme/AppThemeWithLang";
import { expectNoAxeViolations } from "../../test/axe";
import { renderApp } from "../../test/renderApp";
import BlogArticle from "./BlogArticle";
import BlogIndex, { VIEW_KEY } from "./BlogIndex";
import BlogPage from "./BlogPage";
import { blogFolderContents } from "./articles";
import { Callout, RecentArticles } from "./embeds";
import { mdxComponents, MDX_EMBEDS } from "./mdxComponents";

/* The Blog's screens over its shipped articles (`articles/`): the index as a list and as cards, an article and its sections, the one route. */

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    parse: vi.fn(async () => ({ diagramType: "flowchart-v2" })),
    render: vi.fn(async () => ({ svg: '<svg data-drawn="yes"></svg>' })),
  },
}));

const renderAt = (path: string, which: "index" | "article") =>
  render(
    <AppThemeWithLang>
      <MemoryRouter initialEntries={[path]}>{which === "index" ? <BlogIndex /> : <BlogArticle />}</MemoryRouter>
    </AppThemeWithLang>,
  );

const GUIDE = "/blog/writing-an-article/guide";
const AGENT_GUIDE = "/blog/writing-an-article/agent-guide";
const DRAFT = "/blog/writing-an-article/a-draft";
const TOUR = "/blog/writing-an-article/the-blog-and-its-tools";
const EDITOR_GUIDE = "/blog/writing-an-article/mdx-editor";
const DIAGRAMS = "/blog/writing-an-article/diagrams";
const COMPONENTS = "/blog/writing-an-article/components";
// The trials are generated from the repository's READMEs (English only, more to come): only the folder and the first are named.
const TRIALS = "/blog/trials";
const FIRST_TRIAL = "/blog/trials/00-initial-research";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the Blog's index", () => {
  it("is its introduction, then its folders as cards", async () => {
    renderAt("/blog?view=cards", "index");
    expect(screen.getByRole("heading", { level: 1, name: "Blog" })).toBeInTheDocument();
    expect(await screen.findByText(/Every page here is generated from a write-up in the repository/)).toBeInTheDocument();
    const folders = within(screen.getByTestId("blog-folders")).getAllByRole("link");
    expect(folders.map((c) => c.getAttribute("href"))).toEqual([TRIALS, "/blog/writing-an-article"]);
    expect(screen.getByRole("link", { name: "Open Writing an article" })).toHaveAttribute("href", "/blog/writing-an-article");
  });

  it("opens a folder: the trail back and its articles, the draft marked", () => {
    renderAt("/blog/writing-an-article?view=cards", "index");
    expect(screen.getByRole("heading", { level: 1, name: "Writing an article" })).toBeInTheDocument();
    expect(within(screen.getByTestId("blog-index-crumbs")).getByRole("link", { name: "Blog" })).toHaveAttribute("href", "/blog");
    const cards = within(screen.getByTestId("blog-articles")).getAllByRole("link");
    expect(cards.map((c) => c.getAttribute("href"))).toEqual([TOUR, GUIDE, COMPONENTS, DIAGRAMS, EDITOR_GUIDE, DRAFT, AGENT_GUIDE]);
    expect(screen.getByTestId(`blog-draft-${DRAFT.slice("/blog/".length)}`)).toHaveTextContent("Draft");
  });

  it("draws each article as a blog's card: its own picture (or the band), its summary, date and tags, named by its title", async () => {
    const { container } = renderAt("/blog/writing-an-article?view=cards", "index");
    const card = screen.getByTestId("blog-articles-writing-an-article/mdx-editor");
    expect(within(card).getByRole("link", { name: "Using the MDX editor" })).toHaveAttribute("href", EDITOR_GUIDE);
    expect(within(card).getByRole("img", { name: /The MDX editor — an article's MDX source/ }).getAttribute("src")).toMatch(/mdx-editor-editor/);
    expect(within(card).getByRole("heading", { level: 3, name: "Using the MDX editor" })).toBeInTheDocument();
    for (const words of ["Write, preview and save", "Dec 9, 2026", "editor", "mdx", "guide"]) expect(card).toHaveTextContent(words);
    // One folder's cards need no folder name over their titles.
    expect(within(card).queryByText("Writing an article")).toBeNull();
    // No `image` in its frontmatter: the tinted band, and no picture.
    const plain = screen.getByTestId("blog-articles-writing-an-article/guide");
    expect(within(plain).getByTestId("blog-articles-writing-an-article/guide-band")).toBeInTheDocument();
    expect(within(plain).queryByRole("img")).toBeNull();
    await expectNoAxeViolations(container);
  });

  it("names each card's folder over its title when the cards come from several folders (RecentArticles)", () => {
    render(
      <AppThemeWithLang>
        <MemoryRouter>
          <RecentArticles count={100} />
        </MemoryRouter>
      </AppThemeWithLang>,
    );
    const grid = screen.getByTestId("blog-recent-articles");
    expect(within(grid).getByTestId("blog-recent-articles-trials/00-initial-research")).toHaveTextContent("Trials");
    expect(within(grid).getByTestId("blog-recent-articles-writing-an-article/guide")).toHaveTextContent("Writing an article");
  });

  it("is in Hebrew under Hebrew — the folders' own Hebrew names, and the Blog's English introduction where it has no Hebrew one", async () => {
    await i18n.changeLanguage("he");
    renderAt("/blog?view=cards", "index");
    expect(screen.getByRole("heading", { level: 1, name: "בלוג" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "פתיחת כתיבת מאמר" })).toBeInTheDocument();
    // The Blog's index is English only: its introduction falls back to English, marked as English.
    const intro = await screen.findByText(/Every page here is generated from a write-up in the repository/);
    expect(intro.closest("[lang='en']")).not.toBeNull();
  });
});

describe("the Blog's list", () => {
  const table = () => screen.getByRole("table", { name: "Every folder and article" });
  const links = () => within(table()).getAllByRole("link").map((a) => a.getAttribute("href"));

  it("opens as the list: every folder and article under the page, folders open, each name a link", async () => {
    const { container } = renderAt("/blog", "index");
    expect(screen.queryByTestId("blog-folders")).not.toBeInTheDocument();
    expect(within(table()).getByRole("button", { name: "Collapse Writing an article" })).toHaveAttribute("aria-expanded", "true");
    expect(within(table()).getByRole("link", { name: "Open Writing an article" })).toHaveAttribute("href", "/blog/writing-an-article");
    expect(links()).toEqual(expect.arrayContaining([GUIDE, FIRST_TRIAL, TRIALS]));
    await expectNoAxeViolations(container);
  });

  it("closes and opens a folder by its arrow or its row, and all of them at once", async () => {
    const user = userEvent.setup();
    renderAt("/blog", "index");
    await user.click(within(table()).getByRole("button", { name: "Collapse Writing an article" }));
    expect(links()).not.toContain(GUIDE);
    // a click on the folder's row, off its name's link
    await user.click(within(table()).getByRole("link", { name: "Open Writing an article" }).closest("tr")!.querySelectorAll("td")[2]);
    expect(links()).toContain(GUIDE);
    await user.click(screen.getByRole("button", { name: "Collapse all" }));
    expect(links()).not.toContain(GUIDE);
    await user.click(screen.getByRole("button", { name: "Expand all" }));
    expect(links()).toContain(GUIDE);
  });

  it("searches, opening the folders it finds in", async () => {
    const user = userEvent.setup();
    renderAt("/blog", "index");
    await user.click(screen.getByRole("button", { name: "Collapse all" }));
    await user.type(screen.getByRole("searchbox", { name: "Search the articles" }), "frontmatter");
    await waitFor(() => expect(links()).toContain(GUIDE));
    expect(links()).not.toContain(FIRST_TRIAL);
    expect(screen.getByRole("button", { name: "Collapse all" })).toBeDisabled();
    await user.clear(screen.getByRole("searchbox", { name: "Search the articles" }));
    await user.type(screen.getByRole("searchbox", { name: "Search the articles" }), "no such words");
    expect(await within(table()).findByText("No article matches the search")).toBeInTheDocument();
  });

  it("lists only what is under a folder's page", () => {
    renderAt("/blog/writing-an-article", "index");
    expect([...links()].sort()).toEqual([TOUR, GUIDE, COMPONENTS, DIAGRAMS, EDITOR_GUIDE, DRAFT, AGENT_GUIDE].sort());
  });

  it("switches to the cards and remembers it", async () => {
    const user = userEvent.setup();
    const { unmount } = renderAt("/blog", "index");
    await user.click(screen.getByRole("button", { name: "Cards" }));
    expect(screen.getByTestId("blog-folders")).toBeInTheDocument();
    expect(VIEW_KEY).toBe("credits.blog.view");
    expect(localStorage.getItem(VIEW_KEY)).toBe("cards");
    unmount();
    renderAt("/blog", "index");
    expect(screen.getByTestId("blog-folders")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});

describe("a Blog article", () => {
  it("is its title as h1 and its dates, then its document — prose, tables, code, inline code and an embed", async () => {
    const { container } = renderAt(GUIDE, "article");
    expect(screen.getByRole("heading", { level: 1, name: "The author guide" })).toBeInTheDocument();
    expect(screen.getByTestId("article-dates")).toHaveTextContent("Published Nov 28, 2026");
    expect(await screen.findByRole("heading", { level: 2, name: "2. The frontmatter" })).toBeInTheDocument();
    expect(screen.getAllByRole("table").length).toBeGreaterThanOrEqual(2);
    expect(container.querySelector("pre")).toHaveTextContent("title: My topic");
    expect(screen.getAllByText("src/views/blog/mdxComponents.tsx")[0].tagName).toBe("CODE");
    // `<NavCards folder="trials" />`, live: a card per trial, each a link to its page.
    expect(within(screen.getByTestId("blog-nav-cards")).getAllByRole("link").map((link) => link.getAttribute("href"))).toContain("/blog/trials/00-initial-research");
    await expectNoAxeViolations(container);
  });

  it("embeds an image beside it, named, with its caption, and draws a mermaid fence as a diagram", async () => {
    const { container } = renderAt(GUIDE, "article");
    expect(screen.getByRole("heading", { level: 1, name: "The author guide" })).toBeInTheDocument();
    const picture = await screen.findByRole("img", { name: /A small sketch of the app's window: a blue header/ });
    expect(picture.getAttribute("src")).toMatch(/sample-image.*\.png/);
    expect(screen.getByTestId("article-image-caption")).toHaveTextContent("An image beside the article, at 60% of the column, rounded and bordered.");
    // The one live diagram (the other fence is an example inside a longer one, shown as code).
    await waitFor(() => expect(screen.getByTestId("article-diagram")).toHaveAttribute("data-state", "rendered"));
    expect(screen.getByRole("img", { name: "Writing, checking, publishing" })).toBeInTheDocument();
    // A link into the app, written from the root, goes through the router.
    expect(within(screen.getByTestId("article-body")).getByRole("link", { name: "Components gallery" })).toHaveAttribute("href", COMPONENTS);
    await expectNoAxeViolations(container);
  });

  it("shows its sections in a drawer, h3s nested under their h2", async () => {
    Element.prototype.scrollIntoView = vi.fn();
    const user = userEvent.setup();
    renderAt(GUIDE, "article");
    const drawer = await screen.findByTestId("blog-article-sections");
    expect(await screen.findByTestId("blog-sections-toggle")).toHaveAttribute("aria-expanded", "true");
    expect(await within(drawer).findByRole("button", { name: "6. Images" })).toBeInTheDocument();
    // The heading got an anchor id, and picking the row scrolls to it.
    await user.click(within(drawer).getByRole("button", { name: "6. Images" }));
    expect(screen.getByRole("heading", { level: 2, name: "6. Images" }).id).toBe("6-images");
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled();
    // The toggle closes and reopens it.
    await user.click(screen.getByTestId("blog-sections-toggle"));
    expect(screen.getByTestId("blog-sections-toggle")).toHaveAttribute("aria-expanded", "false");
    await user.click(screen.getByTestId("blog-sections-toggle"));
    expect(screen.getByTestId("blog-sections-toggle")).toHaveAttribute("aria-expanded", "true");
  });

  it("lists its folder's articles under the sections, in the sidebar's order, itself marked", async () => {
    renderAt(EDITOR_GUIDE, "article");
    const drawer = await screen.findByTestId("blog-article-sections");
    const nav = await within(drawer).findByRole("navigation", { name: "Writing an article" });
    const expected = blogFolderContents("writing-an-article").articles.map((article) => article.title.en);
    expect(within(nav).getAllByRole("link").map((link) => link.textContent)).toEqual(expected);
    expect(within(nav).getByRole("link", { name: "Using the MDX editor" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Drawing diagrams" })).toHaveAttribute("href", DIAGRAMS);
    expect(within(nav).getByRole("link", { name: "Drawing diagrams" })).not.toHaveAttribute("aria-current");
    await expectNoAxeViolations(drawer);
  });

  it("names the folder and its articles in Hebrew under Hebrew", async () => {
    await i18n.changeLanguage("he");
    renderAt(GUIDE, "article");
    const nav = await screen.findByRole("navigation", { name: "כתיבת מאמר" });
    expect(within(nav).getByRole("link", { name: "המדריך לכותבים" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "הבלוג והכלים שלו" })).toHaveAttribute("href", TOUR);
  });

  it("is in Hebrew where it is written in Hebrew", async () => {
    await i18n.changeLanguage("he");
    renderAt(GUIDE, "article");
    expect(screen.getByRole("heading", { level: 1, name: "המדריך לכותבים" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { level: 2, name: "1. הקובץ" })).toBeInTheDocument();
    expect(screen.queryByTestId("article-fallback")).not.toBeInTheDocument();
  });

  it("shows an English-only article under Hebrew left to right, marked as English — title and body", async () => {
    await i18n.changeLanguage("he");
    renderAt(DRAFT, "article");
    const heading = screen.getByRole("heading", { level: 1, name: "A draft" });
    expect(heading.querySelector("[lang='en'][dir='ltr']")).not.toBeNull();
    expect(screen.getByTestId("article-draft")).toHaveTextContent("טיוטה");
    const english = await screen.findByText(/This page is unfinished on purpose/);
    expect(english.closest("[lang='en']")).not.toBeNull();
    expect(english.closest("[dir='ltr']")).not.toBeNull();
  });

  it("says so for an address that names no article, with no sections drawer", () => {
    renderAt("/blog/writing-an-article/nowhere", "article");
    expect(screen.getByTestId("blog-article-missing")).toHaveTextContent("There is no article at this address.");
    expect(screen.queryByTestId("blog-sections-toggle")).not.toBeInTheDocument();
  });
});

describe("a series", () => {
  // This site's series are generated from the trials' groups (scripts/trial-covers.mjs): "Getting set up" is 00–03.
  const SERIES = "/blog/series/getting-set-up";
  const [T00, T01, T02, T03] = ["00-initial-research", "01-ant-sign-in", "02-claude-p", "03-lean-claude-p"].map((name) => `/blog/trials/${name}`);
  const renderPage = (path: string) =>
    render(
      <AppThemeWithLang>
        <MemoryRouter initialEntries={[path]}>
          <BlogPage />
        </MemoryRouter>
      </AppThemeWithLang>,
    );
  const hrefs = (inside: HTMLElement) => within(inside).getAllByRole("link").map((link) => link.getAttribute("href"));

  it("is on each article of it: the part under the title, the parts in the panel, the ones before and after at the end", async () => {
    const { container } = renderPage(T01);
    const line = await screen.findByTestId("article-series");
    expect(line).toHaveTextContent("Series: Getting set up · Part 2 of 4");
    expect(within(line).getByRole("link", { name: "Getting set up" })).toHaveAttribute("href", SERIES);
    const panel = await screen.findByRole("navigation", { name: "Getting set up" });
    expect(hrefs(panel)).toEqual([T00, T01, T02, T03]);
    expect(within(panel).getByRole("link", { name: /^2\. 01 — ant sign-in/ })).toHaveAttribute("aria-current", "page");
    const onward = screen.getByRole("navigation", { name: "Series: Getting set up" });
    expect(hrefs(onward)).toEqual([T00, T02]);
    expect(within(onward).getByRole("link", { name: /00 — Initial research.*Previous part/ })).toBeInTheDocument();
    expect(within(onward).getByRole("link", { name: /02 — Headless Claude Code.*Next part/ })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("starts with no previous part and ends with no next one", async () => {
    const { unmount } = renderPage(T00);
    expect(hrefs(await screen.findByTestId("article-series-nav"))).toEqual([T01]);
    unmount();
    renderPage(T03);
    expect(hrefs(await screen.findByTestId("article-series-nav"))).toEqual([T02]);
  });

  it("is not on an article in none", () => {
    renderPage(AGENT_GUIDE);
    expect(screen.queryByTestId("article-series")).toBeNull();
    expect(screen.queryByTestId("article-series-nav")).toBeNull();
  });

  it("has a page: the trail, its introduction and its articles, numbered in order", async () => {
    const { container } = renderPage(SERIES);
    expect(screen.getByRole("heading", { level: 1, name: "Getting set up" })).toBeInTheDocument();
    expect(hrefs(screen.getByTestId("blog-series-crumbs"))).toEqual(["/blog", "/blog/series"]);
    expect(await screen.findByText(/Trials 00–03, in the order they ran/)).toBeInTheDocument();
    const parts = screen.getByTestId("blog-series-parts");
    expect(parts.tagName).toBe("OL");
    expect(hrefs(parts)).toEqual([T00, T01, T02, T03]);
    await expectNoAxeViolations(container);
  });

  it("is a card on the page of them all, its words in English under Hebrew (the series have no Hebrew files)", async () => {
    await i18n.changeLanguage("he");
    const { container } = renderPage("/blog/series");
    expect(screen.getByRole("heading", { level: 1, name: "Series" })).toBeInTheDocument();
    const card = screen.getByTestId("blog-series-card-series/getting-set-up");
    expect(within(card).getByRole("link", { name: "Getting set up" })).toHaveAttribute("href", SERIES);
    expect(card).toHaveTextContent("4 מאמרים");
    await expectNoAxeViolations(container);
  });
});

describe("the Blog's one route, in the shell", () => {
  it("serves a folder, an article and an old address from the same splat, titling each page", async () => {
    const { router } = renderApp("/blog/writing-an-article");
    expect(await screen.findByTestId("blog-index")).toBeInTheDocument();
    await waitFor(() => expect(document.title).toBe("Writing an article — Blog — Claude API credit trials"));
    await router.navigate(GUIDE);
    expect(await screen.findByRole("heading", { level: 1, name: "The author guide" })).toBeInTheDocument();
    await waitFor(() => expect(document.title).toBe("The author guide — Blog — Claude API credit trials"));
    await router.navigate("/blog/writing-an-article/draft?x=1#top");
    await waitFor(() => expect(router.state.location.pathname).toBe(DRAFT));
    expect(router.state.location.search).toBe("?x=1");
  });

  it("titles the Blog's own index by the route alone, and a missing page as not found", async () => {
    const { router } = renderApp("/blog");
    await waitFor(() => expect(document.title).toBe("Blog — Claude API credit trials"));
    await router.navigate("/blog/nowhere");
    expect(await screen.findByTestId("blog-article-missing")).toBeInTheDocument();
  });

  it("fills the sidebar with the docs alone — the Blog's folders and articles, Development pinned below", async () => {
    const user = userEvent.setup();
    renderApp(GUIDE);
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    expect(within(nav).getByRole("link", { name: "The author guide" })).toHaveAttribute("aria-current", "page");
    // Scoped to the Blog (`handle.sidebarScope`): its contents, not its own row; Development (dev-only) at the foot.
    expect(within(nav).queryByRole("link", { name: "Blog" })).toBeNull();
    expect(within(nav).getByRole("link", { name: "Trials" })).toHaveAttribute("href", TRIALS);
    expect(within(nav).getByRole("button", { name: "Development" })).toHaveAttribute("aria-expanded", "false");
    expect(within(nav).getByRole("button", { name: "Close Writing an article" })).toHaveAttribute("aria-expanded", "true");
    expect(within(nav).getByRole("link", { name: /A draft/ })).toHaveAttribute("href", DRAFT);
    expect(within(nav).getByTestId("nav-draft-/blog/writing-an-article/a-draft")).toHaveTextContent("Draft");
    await user.click(within(nav).getByRole("button", { name: "Open Trials" }));
    expect(within(nav).getAllByRole("link").map((link) => link.getAttribute("href"))).toContain(FIRST_TRIAL);
  });
});

describe("a callout (`<Callout>`)", () => {
  const renderCallout = (props: Parameters<typeof Callout>[0]) =>
    render(
      <AppThemeWithLang>
        <Callout {...props} />
      </AppThemeWithLang>,
    );

  it("is a note in the text, never announced: its kind's name over its words", async () => {
    renderCallout({ type: "warning", children: <p>Back up first.</p> });
    expect(screen.queryByRole("alert")).toBeNull();
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("WarningBack up first.");
    expect(note.className).toMatch(/colorWarning/);
    await expectNoAxeViolations(note);
  });

  it("takes its own heading, defaults to a note, and names its kind in Hebrew under Hebrew", async () => {
    renderCallout({ title: "Without a start page", children: "Words." });
    expect(screen.getByRole("note")).toHaveTextContent("Without a start pageWords.");
    expect(screen.getByTestId("callout-note")).toBeInTheDocument();
    await i18n.changeLanguage("he");
    renderCallout({ type: "tip", children: "מילים." });
    expect(screen.getByTestId("callout-tip")).toHaveTextContent("טיפמילים.");
  });
});

/* The docs embeds (`docEmbeds.tsx`), each from its own `MDX_EMBEDS` example compiled as the build compiles an article. */
describe("the docs embeds, from their examples", () => {
  const exampleOf = (name: string) => MDX_EMBEDS.find((embed) => embed.name === name)!.example;
  const renderMdx = async (source: string) => {
    const { default: Content } = await evaluate(source, { ...runtime, remarkPlugins: [remarkGfm] });
    const map = mdxComponents({ code: "Code", table: "Table", task: { done: "Done:", open: "To do:" }, diagram: { diagram: "Diagram", source: "Source", error: "Error" } });
    return render(
      <AppThemeWithLang>
        <MemoryRouter>
          <Content components={map} />
        </MemoryRouter>
      </AppThemeWithLang>,
    );
  };

  it("<Tabs>: a named strip of its <Tab>s, the first one shown, another on a click", async () => {
    const user = userEvent.setup();
    await renderMdx(exampleOf("Tabs"));
    const strip = screen.getByRole("tablist", { name: "Package manager" });
    expect(within(strip).getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["yarn", "npm"]);
    expect(screen.getByRole("tabpanel")).toHaveTextContent("yarn add my-package");
    await user.click(within(strip).getByRole("tab", { name: "npm" }));
    expect(screen.getByRole("tabpanel")).toHaveTextContent("npm install my-package");
    expect(screen.getByRole("tabpanel")).toHaveAccessibleName("npm");
    await expectNoAxeViolations(screen.getByTestId("article-tabs"));
  });

  it("<Tabs> names its strip \"Tabs\" without a label, in Hebrew under Hebrew; a lone <Tab> is a labelled block", async () => {
    const first = await renderMdx('<Tabs><Tab label="a">A</Tab></Tabs>');
    expect(screen.getByRole("tablist", { name: "Tabs" })).toBeInTheDocument();
    first.unmount();
    await i18n.changeLanguage("he");
    await renderMdx('<Tabs><Tab label="א">א</Tab></Tabs>');
    expect(screen.getByRole("tablist", { name: "לשוניות" })).toBeInTheDocument();
    await renderMdx(exampleOf("Tab"));
    expect(screen.getByTestId("article-tab")).toHaveTextContent("yarnWhat this tab says.");
  });

  it("<Steps>: its numbered list, each item a step", async () => {
    await renderMdx(exampleOf("Steps"));
    const steps = screen.getByTestId("article-steps");
    const items = within(steps).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Install the tools");
    expect(within(items[1]).getByText("yarn dev")).toBeInTheDocument();
    await expectNoAxeViolations(steps);
  });

  it("<Details>: closed, its summary a line that opens it, Markdown inside", async () => {
    const user = userEvent.setup();
    await renderMdx(exampleOf("Details"));
    const details = screen.getByTestId("article-details");
    expect(details).not.toHaveAttribute("open");
    await user.click(screen.getByText("Why does it fail offline?"));
    expect(details).toHaveAttribute("open");
    expect(details).toHaveTextContent("The answer, for the readers who want it.");
    await expectNoAxeViolations(details);
    await renderMdx('<Details summary="Open" open>Words</Details>');
    expect(screen.getAllByTestId("article-details")[1]).toHaveAttribute("open");
  });

  it("<Kbd>: keys in the text, left to right", async () => {
    await renderMdx(exampleOf("Kbd"));
    const keys = document.querySelectorAll("kbd");
    expect([...keys].map((key) => key.textContent)).toEqual(["Ctrl", "K"]);
    expect(keys[0]).toHaveAttribute("dir", "ltr");
  });

  it("<FileTree>: its fence as nested lists, folders and files, notes beside them, left to right", async () => {
    await renderMdx(exampleOf("FileTree"));
    const tree = screen.getByTestId("article-file-tree");
    expect(tree).toHaveAttribute("dir", "ltr");
    const [top] = within(tree).getAllByRole("list");
    const rows = within(top).getAllByRole("listitem", { hidden: false });
    expect(rows.map((row) => row.firstElementChild?.textContent)).toEqual(["src/", "views/", "blog/the Blog", "main.tsxthe entry", "package.json"]);
    expect(within(tree).queryByRole("code")).toBeNull();
    await expectNoAxeViolations(tree);
  });

  it("<FileTree> with no fence draws nothing", async () => {
    await renderMdx("<FileTree>Just words.</FileTree>");
    expect(screen.queryByTestId("article-file-tree")).toBeNull();
  });
});
