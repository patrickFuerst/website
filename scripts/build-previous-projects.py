#!/usr/bin/env python3
"""Render the previous-projects archive into public/projects/.

The 2011–2017 portfolio from the old WordPress site was imported once into
content/previous-projects.json (clean HTML per project; media already sits
in public/projects/<slug>/). This script turns that data into static pages
that keep the old site's layout: a thumbnail grid and two-column project
pages.

Usage:
    scripts/build-previous-projects.py

Rewrites public/projects/index.html and public/projects/<slug>/index.html.
Pages use inline CSS only, so they fit the production CSP (default-src
'none'; style-src 'unsafe-inline'; img-src 'self'). Videos are poster images
linking out to Vimeo/YouTube, since frames are not allowed. The footer's
copyright runs to the year of the build.
"""

import html
import json
import re
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECTS = REPO_ROOT / "content" / "previous-projects.json"
OUT = REPO_ROOT / "public" / "projects"
SITE = "https://patrickfuerst.at"

CSS = """
      :root {
        color-scheme: light;
        --bg: #ffffff;
        --ink: #333333;
        --text: #8e8e8e;
        --faint: #cccccc;
        --rule: #dddddd;
        --accent: #03b1d2;
        /* the old theme used Fjalla One; webfonts are blocked by the CSP,
           so fall back to the closest condensed system faces */
        --display: "Fjalla One", "Avenir Next Condensed", "Roboto Condensed",
          "Arial Narrow", sans-serif-condensed, "Helvetica Neue", Arial, sans-serif;
        --body: "Helvetica Neue", Helvetica, Arial, sans-serif;
      }
      * {
        margin: 0;
        box-sizing: border-box;
      }
      body {
        background: var(--bg);
        color: var(--text);
        font: 13px/1.5 var(--body);
      }
      a {
        color: var(--accent);
        text-decoration: none;
      }
      a:hover {
        text-decoration: underline;
      }
      .page {
        max-width: 960px;
        margin: 0 auto;
        padding: clamp(1.5rem, 6vh, 3.5rem) 13px 3rem;
      }

      .home {
        margin-bottom: 1.25rem;
        font-size: 12px;
      }
      .home a {
        color: var(--text);
        transition: color 0.2s ease;
      }
      .home a:hover {
        color: var(--accent);
        text-decoration: none;
      }

      h1 {
        margin-bottom: 0.4rem;
        color: var(--ink);
        font: 600 28px/1.5 var(--display);
        font-stretch: condensed;
        text-transform: uppercase;
      }
      h1 .back {
        margin-right: 0.35em;
        color: var(--ink);
        transition: color 0.2s ease;
      }
      h1 .back:hover {
        color: var(--accent);
        text-decoration: none;
      }
      .lede {
        margin-bottom: 1.6rem;
        font-style: italic;
      }

      /* grid of projects */
      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
        gap: 6px 8px;
        list-style: none;
        padding: 0;
      }
      .tile a {
        display: block;
        padding-bottom: 15px;
        border-bottom: 3px solid transparent;
        color: var(--text);
        text-align: center;
        transition: border-color 0.3s ease-out, color 0.3s ease-out;
      }
      .tile a:hover {
        border-bottom-color: var(--accent);
        color: var(--accent);
        text-decoration: none;
      }
      .tile img {
        display: block;
        width: 100%;
        height: auto;
        aspect-ratio: 14 / 9;
        object-fit: cover;
      }
      .tile-title {
        display: block;
        margin-top: 15px;
        font-size: 15px;
        line-height: 1;
      }
      .tile-year {
        display: block;
        margin-top: 10px;
        font-size: 12px;
        font-style: italic;
        line-height: 1;
      }

      /* project page */
      .year {
        margin-bottom: 1.6rem;
        font-style: italic;
      }
      .content p,
      .content ul,
      .content ol,
      .content figure,
      .content blockquote,
      .content .gallery {
        margin-bottom: 19.5px;
      }
      .content ul,
      .content ol {
        padding-left: 2.5em;
      }
      .content h2,
      .content h3,
      .content h4,
      .content h5 {
        margin-bottom: 0.4em;
        color: var(--ink);
        font: 600 15px/1.4 var(--display);
        font-stretch: condensed;
        text-transform: uppercase;
      }
      .content strong {
        color: var(--ink);
      }
      .content img {
        display: block;
        max-width: 100%;
        height: auto;
      }
      .cols {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0 26px;
        align-items: start;
      }
      .cols:has(> .col-wide:first-child) {
        grid-template-columns: 2fr 1fr;
      }
      .cols:has(> .col-narrow:first-child) {
        grid-template-columns: 1fr 2fr;
      }
      .gallery {
        display: grid;
        gap: 6px;
      }
      .gallery figure {
        margin: 0;
      }
      .video > a {
        position: relative;
        display: block;
      }
      .video video {
        display: block;
        width: 100%;
        height: auto;
        background: #000;
      }
      .video .play {
        position: absolute;
        inset: 0;
        width: 64px;
        height: 64px;
        margin: auto;
        border-radius: 50%;
        background: rgba(0, 0, 0, 0.55);
        transition: background-color 0.2s ease;
      }
      .video .play::after {
        content: "";
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-35%, -50%);
        border-style: solid;
        border-width: 11px 0 11px 18px;
        border-color: transparent transparent transparent #fff;
      }
      .video > a:hover .play {
        background: var(--accent);
      }
      .video figcaption {
        margin-top: 6px;
        font-size: 11px;
      }
      .video-gone {
        color: var(--faint);
        font-style: italic;
      }
      .pager {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
        margin-top: 2rem;
        padding-top: 1rem;
        border-top: 1px dashed var(--rule);
      }
      .pager a {
        color: var(--text);
      }
      .pager a:hover {
        color: var(--accent);
        text-decoration: none;
      }
      .pager .next {
        text-align: right;
      }

      footer {
        margin-top: 2.5rem;
        padding-top: 0.75rem;
        border-top: 1px dashed var(--rule);
        color: var(--faint);
        font-size: 11px;
        font-style: italic;
      }
      footer a {
        color: inherit;
        text-decoration: underline;
      }

      @media (max-width: 720px) {
        .cols,
        .cols:has(> .col-wide:first-child),
        .cols:has(> .col-narrow:first-child) {
          grid-template-columns: 1fr;
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .tile a,
        .home a,
        h1 .back,
        .video .play {
          transition: none;
        }
      }
"""


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def summary(markup: str, limit: int = 155) -> str:
    """First real paragraph as plain text, for the meta description."""
    for para in re.findall(r"<p>(.*?)</p>", markup, re.S):
        text = html.unescape(re.sub(r"<[^>]+>", "", para)).strip()
        text = re.sub(r"\s+", " ", text)
        if len(text) > 40:
            return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"
    return ""


def page(*, title: str, description: str, canonical: str, body: str, since: int) -> str:
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(description)}" />
    <link rel="canonical" href="{SITE}{canonical}" />
    <!-- Generated by scripts/build-previous-projects.py from
         content/previous-projects.json; edit those, not this file. -->
    <style>{CSS}    </style>
  </head>
  <body>
    <div class="page">
      <nav class="home"><a href="/">← Home</a></nav>
      <main>
{body}
      </main>
      <footer>
        <p>© {since}–{date.today().year} <a href="/">Patrick Fürst</a></p>
      </footer>
    </div>
  </body>
</html>
"""


def indent(markup: str, spaces: int) -> str:
    pad = " " * spaces
    return "\n".join(pad + line if line.strip() else "" for line in markup.splitlines())


def build() -> None:
    projects = json.loads(PROJECTS.read_text(encoding="utf-8"))
    years = sorted(int(p["year"]) for p in projects if p["year"].isdigit())
    span = f"{years[0]}–{years[-1]}"

    tiles = "\n".join(
        f"""          <li class="tile">
            <a href="/projects/{p['slug']}/">
              <img src="{esc(p['thumbnail']['src'])}" alt="" width="{p['thumbnail']['width']}" height="{p['thumbnail']['height']}" loading="lazy" decoding="async" />
              <span class="tile-title">{esc(p['title'])}</span>
              <span class="tile-year">{esc(p['year'])}</span>
            </a>
          </li>"""
        for p in projects
    )
    index_body = f"""        <h1>Previous projects</h1>
        <p class="lede">Installations, tools and experiments from {span}, carried over from my old website.</p>
        <ul class="grid">
{tiles}
        </ul>"""
    (OUT / "index.html").write_text(
        page(
            title="Previous projects — Patrick Fürst",
            description=f"Installations, tools and experiments by Patrick Fürst, {span}.",
            canonical="/projects/",
            body=index_body,
            since=years[0],
        ),
        encoding="utf-8",
    )

    for i, p in enumerate(projects):
        prev_p = projects[i - 1] if i > 0 else None
        next_p = projects[i + 1] if i + 1 < len(projects) else None
        pager = "\n".join(
            [
                "        <nav class=\"pager\" aria-label=\"More projects\">",
                f'          <a class="prev" href="/projects/{prev_p["slug"]}/">← {esc(prev_p["title"])}</a>'
                if prev_p else "          <span></span>",
                '          <a href="/projects/">All projects</a>',
                f'          <a class="next" href="/projects/{next_p["slug"]}/">{esc(next_p["title"])} →</a>'
                if next_p else "          <span></span>",
                "        </nav>",
            ]
        )
        body = f"""        <article>
          <h1><a class="back" href="/projects/" aria-label="Back to previous projects">←</a>{esc(p['title'])}</h1>
          <p class="year">{esc(p['year'])}</p>
          <div class="content">
{indent(p['html'], 12)}
          </div>
        </article>
{pager}"""
        out = OUT / p["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            page(
                title=f"{p['title']} — Patrick Fürst",
                description=summary(p["html"]) or f"{p['title']}, a project by Patrick Fürst ({p['year']}).",
                canonical=f"/projects/{p['slug']}/",
                body=body,
                since=years[0],
            ),
            encoding="utf-8",
        )
    print(f"Wrote {OUT / 'index.html'} and {len(projects)} project pages")


if __name__ == "__main__":
    build()
