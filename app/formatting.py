"""Turn the model's simple Markdown into safe HTML. All text is escaped first."""
import re

from markupsafe import Markup, escape


def render(text):
    parts = re.split(r"```mermaid\n(.*?)\n```", str(text), flags=re.S)
    return Markup("").join(Markup('<pre class="mermaid">{}</pre>').format(p) if i % 2 else prose(p)
                          for i, p in enumerate(parts))


def prose(text):
    html, open_list = [], None
    for raw in str(text).splitlines():
        line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(raw.strip())))
        item = re.match(r"(?:([-*•])|\d+[.)])\s+(.*)", line)
        heading = re.match(r"#{1,4}\s+(.*)", line)
        kind = ("ul" if item.group(1) else "ol") if item else None
        if open_list and kind != open_list:
            html.append(f"</{open_list}>")
        if kind and kind != open_list:
            html.append(f"<{kind}>")
        open_list = kind
        if item:
            html.append(f"<li>{item.group(2)}</li>")
        elif heading:
            html.append(f'<h3 class="h5 mt-3">{heading.group(1)}</h3>')
        elif line:
            html.append(f"<p>{line}</p>")
    if open_list:
        html.append(f"</{open_list}>")
    return Markup("".join(html))
