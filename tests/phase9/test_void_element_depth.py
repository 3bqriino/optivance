"""Regression tests: HTML void elements must not leave hidden/ignored regions open.

Void elements (input, img, br, meta, ...) have no end tag. When the extractor counted them
as open tags, a hidden region containing one never closed, and the rest of the page was
treated as hidden: a ~2,000-word article was reported as 69 words.
"""

from __future__ import annotations

import unittest

from scripts.crawler.html_extract import extract_html_signals

ARTICLE = " ".join(f"word{i}" for i in range(500))


def _count(body: str) -> int:
    html = f"<!doctype html><html lang='en'><head><title>T</title></head><body>{body}</body></html>"
    return extract_html_signals(html, base_url="https://example.com/").visible_text_word_count


class TestVoidElementDepth(unittest.TestCase):
    def test_hidden_modal_with_input_does_not_hide_rest_of_page(self) -> None:
        body = (
            "<div class='modal' hidden><div><input type='search' placeholder='Search'>"
            "<img src='x.png' alt=''><br><p>modal text</p></div></div>"
            f"<main><article><p>{ARTICLE}</p></article></main>"
        )
        self.assertEqual(_count(body), 500)

    def test_aria_hidden_region_with_self_closing_voids_closes(self) -> None:
        body = (
            "<nav aria-hidden='true'><span>menu<br/>items</span><img src='a.png'/></nav>"
            f"<p>{ARTICLE}</p>"
        )
        self.assertEqual(_count(body), 500)

    def test_hidden_void_element_does_not_hide_following_text(self) -> None:
        body = f"<form><input type='hidden' name='t' hidden><p>{ARTICLE}</p></form>"
        self.assertEqual(_count(body), 500)

    def test_noscript_with_img_closes_ignored_region(self) -> None:
        body = f"<noscript><img src='pixel.gif'></noscript><p>{ARTICLE}</p>"
        self.assertEqual(_count(body), 500)

    def test_stray_void_end_tags_are_ignored(self) -> None:
        body = f"<div hidden><input></input>hidden</div><p>{ARTICLE}</br></p>"
        self.assertEqual(_count(body), 500)

    def test_heading_links_and_images_still_extracted_around_voids(self) -> None:
        html = (
            "<html><head><meta name='description' content='d'><link rel='canonical' href='/a'>"
            "<title>T</title></head><body><div hidden><input></div>"
            "<h1>Title</h1><p><a href='/b'>link</a><img src='c.png' alt='c' width='1' height='1'></p>"
            "</body></html>"
        )
        ext = extract_html_signals(html, base_url="https://example.com/")
        self.assertEqual([h.text for h in ext.headings], ["Title"])
        self.assertEqual([link.anchor_text for link in ext.links], ["link"])
        self.assertEqual(len(ext.images), 1)
        self.assertEqual(ext.canonical_urls, ["https://example.com/a"])
        self.assertEqual(ext.visible_text_word_count, 2)


if __name__ == "__main__":
    unittest.main()
