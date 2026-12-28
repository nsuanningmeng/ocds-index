"""
``extract_`` functions that return the documents to index.

Each dict sets these keys:

url
  The remote URL of the document, which might include a fragment identifier
title
  The title of the document, which might be the page title and the heading text
text
  The plain text content of the document
"""

import logging
from collections import defaultdict

import lxml.html
from lxml import etree
from markdown_it import MarkdownIt

from ocdsindex.exceptions import MissingHeadingError

logger = logging.getLogger(__name__)


def _extract_sphinx_section(section):
    lines = []

    for node in section.xpath("node()[not(self::comment())]"):
        if isinstance(node, str):  # lxml.etree._ElementUnicodeResult
            text = str(node)
        # Index each section separately. Don't index the title as part of the text.
        elif node.tag in {"section", "h1", "h2", "h3", "h4", "h5", "h6"}:
            continue
        else:
            text = node.text_content()

        # Normalize whitespace within a single line.
        lines.extend([" ".join(line.split()) for line in text.splitlines()])

    # Compact newlines.
    return "\n".join(filter(None, lines)), section.attrib["id"]


def _select_div_by_class(tree, class_name):
    return tree.xpath(f"//div[@class and contains(concat(' ', normalize-space(@class), ' '), ' {class_name} ')]")


def extract_sphinx(url, tree):
    """
    Extract one document per section of the page.

    :param str url: the file's remote URL
    :param tree: the file's root HTML element
    :returns: a list of dicts representing the documents to index
    :rtype: list
    """
    # Don't index the text content of script and style HTML elements.
    for element in ("script", "style"):
        etree.strip_elements(tree, element)

    # Don't index the text content of code-block, literalinclude, jsoninclude, etc. directives.
    for section in _select_div_by_class(tree, "highlight-json"):
        section.getparent().remove(section)

    documents = []
    for section in tree.xpath("//*[contains(@role, 'main')]//section"):
        title = tree.xpath("//title/text()")[0].split("—")[0].strip()
        try:
            section_title = section.xpath("h1|h2|h3|h4|h5|h6")[0].text_content().rstrip("¶")
        except IndexError as e:
            logger.exception("No heading found\n%s", lxml.html.tostring(section).decode())
            raise MissingHeadingError from e

        if title != section_title:
            title = f"{title} - {section_title}"

        text, section_id = _extract_sphinx_section(section)

        # A heading immediately followed by a subheading will not have any text. However, some phrases occur only in
        # headings ("Merging specification"), so we include them anyway.
        documents.append(
            {
                "url": f"{url}#{section_id}",
                "title": title,
                "text": text,
            }
        )

    return documents


def _extract_readme(parser, readme):
    tree = lxml.html.fragment_fromstring(parser.render(readme), create_parent=True)

    # The Explorer displays the localized extension name instead of the introductory heading.
    if len(tree) and tree[0].tag == "h1":
        tree.remove(tree[0])

    # As with the Sphinx documentation, omit code blocks and keep inline field names.
    etree.strip_elements(tree, "pre", "script", "style", with_tail=False)
    return "\n".join(" ".join(line.split()) for line in tree.text_content().splitlines() if line.strip())


def extract_extension_explorer(base_url, extensions):
    """
    Extract one document per language from each extension's latest README.

    :param str base_url: the Extension Explorer's base URL
    :param dict extensions: the contents of the Explorer's ``extensions.json`` file
    :returns: a dict mapping language codes to lists of documents to index
    :rtype: dict
    """
    base_url = base_url.rstrip("/")
    parser = MarkdownIt("default", {"html": True})
    documents = defaultdict(list)

    for identifier, extension in extensions.items():
        latest = extension["latest_version"]
        version = extension["versions"][latest]
        names = extension["name"]
        for language, readme in version.get("readme", {}).items():
            if readme and readme.strip():
                documents[language].append(
                    {
                        "url": f"{base_url}/{language}/extensions/{identifier}/{latest}/",
                        "title": names.get(language) or names.get("en") or identifier,
                        "text": _extract_readme(parser, readme),
                    }
                )

    return documents
