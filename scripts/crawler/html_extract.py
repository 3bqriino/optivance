"""Fault-tolerant stdlib HTML signal extractor for Tier 1 technical SEO audits."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

_LINK_HEADER_PART_RE = re.compile(r"<([^>]+)>\s*((?:;\s*[^,]+)*)")
_LINK_PARAM_RE = re.compile(r';\s*([A-Za-z0-9_-]+)\s*=\s*(?:"([^"]*)"|([^\s;]+))')
_WORD_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
_BLOCK_BREAK_TAGS: frozenset[str] = frozenset(
    {
        "address", "article", "aside", "blockquote", "br", "dd", "details", "dialog",
        "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
        "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "nav",
        "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "tfoot",
        "th", "thead", "tr", "ul",
    }
)
# HTML void elements never receive an end tag, so they must not change the open-tag
# depth. Counting them leaves the depth too high, and a hidden or ignored region that
# contains one (e.g. an <input> inside a hidden modal) never closes.
_VOID_TAGS: frozenset[str] = frozenset(
    {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "keygen", "link",
        "meta", "param", "source", "track", "wbr",
    }
)


_META_DATE_KEYS = frozenset(
    {
        "article:published_time",
        "article:modified_time",
        "og:updated_time",
        "date",
        "pubdate",
        "publish_date",
        "last-modified",
        "dcterms.modified",
        "dcterms.created",
    }
)


@dataclass(frozen=True)
class ExtractedHeading:
    level: int  # 1..6
    text: str


@dataclass(frozen=True)
class ExtractedLink:
    href: str
    resolved_url: str | None
    anchor_text: str
    rel: tuple[str, ...]
    is_nofollow: bool


@dataclass(frozen=True)
class ExtractedImage:
    src: str
    alt: str | None  # None = attribute missing; "" = explicit empty alt
    width: str | None
    height: str | None
    loading: str | None


@dataclass(frozen=True)
class ExtractedMicrodataItem:
    itemtype: str | None
    properties: dict[str, list[str]]


@dataclass
class ExtractedHTML:
    """All technical SEO signals extracted from a single HTML document."""

    title: str | None = None
    title_count: int = 0
    meta_descriptions: list[str] = field(default_factory=list)
    meta_robots: list[str] = field(default_factory=list)
    viewport: str | None = None
    html_lang: str | None = None
    canonical_urls: list[str] = field(default_factory=list)
    hreflang_links: list[tuple[str, str]] = field(default_factory=list)  # (hreflang, resolved_href)
    open_graph: dict[str, str] = field(default_factory=dict)
    twitter_cards: dict[str, str] = field(default_factory=dict)
    headings: list[ExtractedHeading] = field(default_factory=list)
    links: list[ExtractedLink] = field(default_factory=list)
    images: list[ExtractedImage] = field(default_factory=list)
    json_ld_blocks: list[str] = field(default_factory=list)
    microdata_items: list[ExtractedMicrodataItem] = field(default_factory=list)
    render_blocking_scripts: list[str] = field(default_factory=list)
    render_blocking_stylesheets: list[str] = field(default_factory=list)
    visible_text_sample: str = ""
    visible_text_word_count: int = 0
    # (level, heading text, lead text) for H2-H4 sections: the first visible text after each heading.
    heading_sections: list[tuple[int, str, str]] = field(default_factory=list)
    list_count: int = 0
    table_count: int = 0
    time_datetimes: list[str] = field(default_factory=list)
    # Publication/update dates declared in <meta> (article:published_time, article:modified_time, ...).
    meta_dates: dict[str, str] = field(default_factory=dict)
    # <link rel="next"/"prev"> targets (resolved). Google no longer uses them; recorded for reporting only.
    pagination_links: dict[str, str] = field(default_factory=dict)
    # <meta name="author"> and <link rel="author"> (E-E-A-T evidence).
    meta_author: str | None = None
    author_links: list[str] = field(default_factory=list)


class _SEOHTMLParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.result = ExtractedHTML()
        self._in_head = False
        self._in_title = False
        self._title_buf: list[str] = []
        self._heading_level: int | None = None
        self._heading_buf: list[str] = []
        self._in_anchor = False
        self._anchor_attrs: dict[str, str] = {}
        self._anchor_buf: list[str] = []
        self._in_jsonld = False
        self._jsonld_buf: list[str] = []
        self._in_ignored_text = False
        self._ignored_depth = 0
        self._hidden_depth = 0
        self._text_chunks: list[str] = []
        self._text_len = 0
        self._word_count = 0
        self._prev_ended_in_word = False
        self._microdata_stack: list[tuple[int, ExtractedMicrodataItem]] = []
        self._tag_depth = 0
        self._active_itemprop: tuple[int, str, list[str]] | None = None
        self._section: tuple[int, str, list[str], int] | None = None  # (level, heading, lead chunks, lead length)

    _SECTION_LEAD_CHARS = 320
    _MAX_SECTIONS = 60

    def _close_section(self) -> None:
        if self._section is not None and len(self.result.heading_sections) < self._MAX_SECTIONS:
            level, heading, chunks, _ = self._section
            lead = " ".join(" ".join(chunks).split())[: self._SECTION_LEAD_CHARS]
            self.result.heading_sections.append((level, heading, lead))
        self._section = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        is_void = t in _VOID_TAGS
        if not is_void:
            self._tag_depth += 1
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}

        if t in _BLOCK_BREAK_TAGS:
            self._prev_ended_in_word = False
        # A hidden void element has no content to hide, and no end tag to close the region.
        if not is_void and (
            "hidden" in attr_map or attr_map.get("aria-hidden", "").strip().lower() == "true"
        ):
            if self._hidden_depth == 0:
                self._hidden_depth = self._tag_depth
            self._prev_ended_in_word = False

        if t == "head":
            self._in_head = True
        elif t == "html":
            lang = attr_map.get("lang", "").strip()
            if lang and not self.result.html_lang:
                self.result.html_lang = lang
        elif t == "base":
            href = attr_map.get("href", "").strip()
            if href:
                self.base_url = urljoin(self.base_url, href)
        elif t == "title":
            self._in_title = True
            self._title_buf = []
            self.result.title_count += 1
        elif t == "meta":
            self._handle_meta(attr_map)
        elif t == "link":
            self._handle_link(attr_map)
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._close_section()
            self._heading_level = int(t[1])
            self._heading_buf = []
        elif t in ("ul", "ol"):
            self.result.list_count += 1
        elif t == "table":
            self.result.table_count += 1
        elif t == "time":
            dt = attr_map.get("datetime", "").strip()
            if dt and len(self.result.time_datetimes) < 20:
                self.result.time_datetimes.append(dt)
        elif t == "a":
            self._in_anchor = True
            self._anchor_attrs = attr_map
            self._anchor_buf = []
        elif t == "img":
            raw_alt = None
            for k, v in attrs:
                if k.lower() == "alt":
                    raw_alt = v if v is not None else ""
                    break
            self.result.images.append(
                ExtractedImage(
                    src=attr_map.get("src", "").strip(),
                    alt=raw_alt,
                    width=attr_map.get("width", "").strip() or None,
                    height=attr_map.get("height", "").strip() or None,
                    loading=attr_map.get("loading", "").strip().lower() or None,
                )
            )
        elif t == "script":
            stype = attr_map.get("type", "").strip().lower().split(";", 1)[0]
            if stype == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_buf = []
            else:
                self._in_ignored_text = True
                src = attr_map.get("src", "").strip()
                if (
                    self._in_head
                    and src
                    and "async" not in attr_map
                    and "defer" not in attr_map
                    and stype != "module"
                ):
                    self.result.render_blocking_scripts.append(src)
        elif t in ("style", "noscript", "template"):
            self._in_ignored_text = True
            if self._ignored_depth == 0:
                self._ignored_depth = self._tag_depth
            self._prev_ended_in_word = False

        # Basic Microdata extraction (itemscope / itemtype / itemprop)
        if "itemscope" in attr_map:
            item = ExtractedMicrodataItem(
                itemtype=attr_map.get("itemtype", "").strip() or None,
                properties={},
            )
            self._microdata_stack.append((self._tag_depth, item))
            self.result.microdata_items.append(item)
        if "itemprop" in attr_map and self._microdata_stack:
            prop_name = attr_map["itemprop"].strip()
            if prop_name:
                val = (
                    attr_map.get("content")
                    or attr_map.get("href")
                    or attr_map.get("src")
                    or attr_map.get("datetime")
                    or ""
                ).strip()
                if val:
                    self._microdata_stack[-1][1].properties.setdefault(prop_name, []).append(val)
                elif not is_void:
                    self._active_itemprop = (self._tag_depth, prop_name, [])

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # "<br/>" or "<div/>": a void element only opens; any other element opens and closes.
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _VOID_TAGS:
            # Stray end tags such as "</br>" or "</input>" never opened a level.
            if t in _BLOCK_BREAK_TAGS:
                self._prev_ended_in_word = False
            return
        if t == "head":
            self._in_head = False
        elif t == "title" and self._in_title:
            self._in_title = False
            text = " ".join("".join(self._title_buf).split())
            if self.result.title is None:
                self.result.title = text
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading_level is not None:
            text = " ".join("".join(self._heading_buf).split())
            self.result.headings.append(ExtractedHeading(level=self._heading_level, text=text))
            if 2 <= self._heading_level <= 4 and text:
                self._section = (self._heading_level, text, [], 0)
            self._heading_level = None
            self._heading_buf = []
        elif t == "a" and self._in_anchor:
            self._in_anchor = False
            raw_href = self._anchor_attrs.get("href", "").strip()
            rel_tokens = tuple(
                tok.lower() for tok in self._anchor_attrs.get("rel", "").split() if tok
            )
            resolved: str | None = None
            if raw_href and not raw_href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                resolved = urljoin(self.base_url, raw_href)
            anchor_text = " ".join("".join(self._anchor_buf).split())
            self.result.links.append(
                ExtractedLink(
                    href=raw_href,
                    resolved_url=resolved,
                    anchor_text=anchor_text,
                    rel=rel_tokens,
                    is_nofollow="nofollow" in rel_tokens,
                )
            )
            self._anchor_attrs = {}
            self._anchor_buf = []
        elif t == "script":
            if self._in_jsonld:
                self._in_jsonld = False
                self.result.json_ld_blocks.append("".join(self._jsonld_buf).strip())
                self._jsonld_buf = []
            self._in_ignored_text = False
            self._ignored_depth = 0
            self._prev_ended_in_word = False
        elif t in ("style", "noscript", "template"):
            if self._ignored_depth and self._tag_depth <= self._ignored_depth:
                self._in_ignored_text = False
                self._ignored_depth = 0
            elif not self._ignored_depth:
                self._in_ignored_text = False
            self._prev_ended_in_word = False

        if t in _BLOCK_BREAK_TAGS:
            self._prev_ended_in_word = False
        if self._hidden_depth and self._tag_depth <= self._hidden_depth:
            self._hidden_depth = 0
            self._prev_ended_in_word = False

        if self._active_itemprop is not None and self._tag_depth <= self._active_itemprop[0]:
            _, prop_name, buf = self._active_itemprop
            val = " ".join("".join(buf).split())
            if val and self._microdata_stack:
                self._microdata_stack[-1][1].properties.setdefault(prop_name, []).append(val)
            self._active_itemprop = None

        while self._microdata_stack and self._tag_depth <= self._microdata_stack[-1][0]:
            self._microdata_stack.pop()

        self._tag_depth = max(0, self._tag_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)
        if self._heading_level is not None:
            self._heading_buf.append(data)
        if self._in_anchor:
            self._anchor_buf.append(data)
        if self._in_jsonld:
            self._jsonld_buf.append(data)
        if self._active_itemprop is not None:
            self._active_itemprop[2].append(data)
        if not self._in_head and not self._in_ignored_text and not self._in_jsonld and not self._hidden_depth:
            # Streaming O(1)-memory full-page visible word count across all text nodes
            tokens = _WORD_RE.findall(data)
            if tokens:
                starts_word = bool(data) and (data[0].isalnum())
                ends_word = bool(data) and (data[-1].isalnum())
                if self._prev_ended_in_word and starts_word:
                    self._word_count += len(tokens) - 1
                else:
                    self._word_count += len(tokens)
                self._prev_ended_in_word = ends_word
            elif data.strip() or any(ch.isspace() for ch in data):
                self._prev_ended_in_word = False

            if self._section is not None and self._heading_level is None and self._section[3] < self._SECTION_LEAD_CHARS:
                piece = " ".join(data.split())
                if piece:
                    lvl, head, chunks, ln = self._section
                    chunks.append(piece)
                    self._section = (lvl, head, chunks, ln + len(piece) + 1)

            if self._text_len < 4000:
                cleaned = " ".join(data.split())
                if cleaned:
                    self._text_chunks.append(cleaned)
                    self._text_len += len(cleaned) + 1

    def _handle_meta(self, attr_map: dict[str, str]) -> None:
        name = attr_map.get("name", "").strip().lower()
        prop = attr_map.get("property", "").strip().lower()
        content = attr_map.get("content", "").strip()

        date_key = prop if prop in _META_DATE_KEYS else (name if name in _META_DATE_KEYS else "")
        if date_key and content:
            self.result.meta_dates.setdefault(date_key, content)
        if name == "author" and content and self.result.meta_author is None:
            self.result.meta_author = content
        if name == "description":
            self.result.meta_descriptions.append(content)
        elif name in ("robots", "googlebot", "bingbot"):
            if content:
                for token in content.split(","):
                    cleaned = token.strip().lower()
                    if cleaned:
                        self.result.meta_robots.append(
                            cleaned if name == "robots" else f"{name}:{cleaned}"
                        )
        elif name == "viewport":
            if content and self.result.viewport is None:
                self.result.viewport = content
        elif prop.startswith("og:") and content:
            self.result.open_graph[prop] = content
        elif name.startswith("twitter:") and content:
            self.result.twitter_cards[name] = content

    def _handle_link(self, attr_map: dict[str, str]) -> None:
        rels = {r.lower() for r in attr_map.get("rel", "").split() if r}
        href = attr_map.get("href", "").strip()
        if "canonical" in rels and href:
            self.result.canonical_urls.append(urljoin(self.base_url, href))
        if "alternate" in rels and "hreflang" in attr_map and href:
            hl = attr_map.get("hreflang", "").strip()
            if hl:
                self.result.hreflang_links.append((hl, urljoin(self.base_url, href)))
        if "author" in rels and href and len(self.result.author_links) < 5:
            self.result.author_links.append(urljoin(self.base_url, href))
        for rel_name in ("next", "prev"):
            if rel_name in rels and href:
                self.result.pagination_links.setdefault(rel_name, urljoin(self.base_url, href))
        if "stylesheet" in rels and href and self._in_head:
            media = attr_map.get("media", "").strip().lower()
            if media in ("", "all", "screen"):
                self.result.render_blocking_stylesheets.append(href)


def extract_html_signals(html: str | bytes, *, base_url: str) -> ExtractedHTML:
    """Extract technical SEO signals from HTML bytes or string using Python stdlib."""
    text = html.decode("utf-8", errors="replace") if isinstance(html, bytes) else html
    parser = _SEOHTMLParser(base_url=base_url)
    parser.feed(text)
    parser.close()
    parser._close_section()
    parser.result.visible_text_sample = " ".join(parser._text_chunks)[:4000]
    parser.result.visible_text_word_count = parser._word_count
    return parser.result


def parse_link_header(
    header_values: list[str],
    *,
    base_url: str,
) -> tuple[list[str], list[tuple[str, str]]]:
    """Parse HTTP ``Link`` headers for ``rel=canonical`` and ``rel=alternate; hreflang=...``."""
    canonicals: list[str] = []
    hreflangs: list[tuple[str, str]] = []
    for header in header_values:
        for match in _LINK_HEADER_PART_RE.finditer(header):
            target = urljoin(base_url, match.group(1).strip())
            params_str = match.group(2) or ""
            params: dict[str, str] = {}
            for pm in _LINK_PARAM_RE.finditer(params_str):
                params[pm.group(1).lower()] = (pm.group(2) or pm.group(3) or "").strip()
            rels = {r.lower() for r in params.get("rel", "").split() if r}
            if "canonical" in rels:
                canonicals.append(target)
            if "alternate" in rels and "hreflang" in params:
                hreflangs.append((params["hreflang"], target))
    return canonicals, hreflangs
