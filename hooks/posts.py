"""Build post lists from each post's front matter.

A section page (e.g. projects/index.md) shows its posts where it says <!-- posts -->.
The homepage shows the latest public posts where it says <!-- posts:recent -->.
A post is any .md file in a nav section folder other than index.md:

    ---
    title: 标题
    date: 2026-12-16
    ---
"""

import html
from pathlib import PurePosixPath

from mkdocs.utils import get_relative_url
from mkdocs.utils.meta import get_data

SECTION_MARKER = "<!-- posts -->"
RECENT_MARKER = "<!-- posts:recent -->"
RECENT_COUNT = 5

_posts = []


def _sections(config):
    """Map each nav section folder to its nav title, e.g. {'projects': '折腾'}."""
    sections = {}
    for item in config["nav"] or []:
        if isinstance(item, dict):
            for title, path in item.items():
                if isinstance(path, str) and "/" in path:
                    sections[path.rsplit("/", 1)[0]] = title
    return sections


def on_files(files, config):
    sections = _sections(config)
    _posts.clear()
    for file in files.documentation_pages():
        path = PurePosixPath(file.src_uri)
        folder = str(path.parent)
        if path.name == "index.md" or folder not in sections:
            continue
        markdown, meta = get_data(file.content_string)
        heading = next(
            (line[2:].strip() for line in markdown.splitlines() if line.startswith("# ")),
            None,
        )
        _posts.append(
            {
                "file": file,
                "section": folder,
                "section_title": sections[folder],
                "title": str(meta.get("title") or heading or path.stem),
                "date": str(meta.get("date") or ""),
                "locked": bool(meta.get("level") or meta.get("password")),
            }
        )
    _posts.sort(key=lambda post: post["date"], reverse=True)
    return files


def _render(posts, page, show_section):
    rows = []
    for post in posts:
        href = get_relative_url(post["file"].url, page.url)
        extra = ""
        if post["locked"]:
            extra += '<span class="post-tag">加密</span>'
        if show_section:
            extra += f'<span class="post-tag">{html.escape(post["section_title"])}</span>'
        rows.append(
            "<li>"
            f'<span class="post-date">{html.escape(post["date"] or "—")}</span>'
            f'<a href="{html.escape(href)}">{html.escape(post["title"])}</a>'
            f"{extra}</li>"
        )
    return '\n\n<ul class="post-list">' + "".join(rows) + "</ul>\n\n"


def on_page_markdown(markdown, page, config, files):
    if RECENT_MARKER in markdown:
        public = [post for post in _posts if not post["locked"]][:RECENT_COUNT]
        block = ""
        if public:
            block = '\n\n<p class="post-heading">最近</p>' + _render(public, page, True)
        markdown = markdown.replace(RECENT_MARKER, block)
    if SECTION_MARKER in markdown:
        folder = str(PurePosixPath(page.file.src_uri).parent)
        posts = [post for post in _posts if post["section"] == folder]
        block = _render(posts, page, False) if posts else '\n\n<p class="post-empty">// 还在发酵中</p>\n\n'
        markdown = markdown.replace(SECTION_MARKER, block)
    return markdown
