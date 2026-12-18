"""Conservative conversion of an entire transcript. Never pad or guess a field."""
import re
from html.parser import HTMLParser
from .records import ET, parse, tag, tables, serialize, readable


class HTMLTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.rows = []
        self.headers = set()

    def handle_starttag(self, name, attrs):
        parent = self.stack[-1] if self.stack else ""
        if name == "br" and parent in ("td", "th"):
            self.rows[-1][-1] += "\n"
            return
        if name not in {
            "": ("table",), "table": ("thead", "tbody", "tfoot", "tr"),
            "thead": ("tr",), "tbody": ("tr",), "tfoot": ("tr",),
            "tr": ("th", "td"),
        }.get(parent, ()) or (not parent and self.rows):
            raise ValueError
        if any(k in ("colspan", "rowspan") and v != "1" for k, v in attrs):
            raise ValueError
        if name == "tr":
            self.rows.append([])
        if name in ("td", "th"):
            if name == "th" or "thead" in self.stack:
                self.headers.add((len(self.rows)-1, len(self.rows[-1])))
            self.rows[-1].append("")
        self.stack.append(name)

    def handle_endtag(self, name):
        if not self.stack or self.stack.pop() != name:
            raise ValueError

    def handle_data(self, data):
        if self.stack and self.stack[-1] in ("td", "th"):
            self.rows[-1][-1] += data
        elif data.strip():
            raise ValueError


def transcript(xml):
    # Legacy Line XML can contain significant leading and trailing tabs.
    root = parse(xml)
    if root is None or tag(root).lower() == 'table':
        return xml
    lines = [e for e in root.iter() if tag(e) == "Line"]
    if lines and not tables(root):
        return "\n".join("".join(e.itertext()) for e in lines)
    return readable(xml) if tag(root) == "HistoricalDocument" else xml


def convert(text, mode="auto"):
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    fence = re.fullmatch(r"\x60{3}(?:html|xml|markdown|tsv|text)?[ \t]*\n(.*)\n\x60{3}", text, re.S|re.I)
    if fence:
        text = fence[1]
    if not text.strip() or "<!" in text or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        return None
    lines = text.split("\n")
    headers = set()
    if mode == "lines":
        rows = [[s] for s in lines]
    elif mode == "auto" and text.lstrip().startswith("<"):
        root = parse(text)
        if tables(root):
            return text
        parser = HTMLTable()
        try:
            parser.feed(text)
            parser.close()
        except (ValueError, AssertionError):
            return None
        if parser.stack:
            return None
        rows, headers, mode = parser.rows, parser.headers, "html"
    elif mode == "auto" and "\t" in text:
        mode = "tabs"
        rows = [s.split("\t") for s in lines]
    elif mode == "auto":
        if any("|" not in s or "\\|" in s or "\x60" in s for s in lines):
            return None
        rows = [[v.strip() for v in s.strip().removeprefix("|").removesuffix("|").split("|")] for s in lines]
        if len(rows) < 3 or len(rows[1]) != len(rows[0]) or not all(
            re.fullmatch(r":?-{3,}:?", v) for v in rows[1]
        ):
            return None
        rows.pop(1)
        headers = {(0, j) for j in range(len(rows[0]))}
        mode = "markdown"
    elif mode == "spaces":
        rows = [re.split(" {2,}", s.strip(" ")) for s in lines]
    else:
        rows = [s.split(mode) for s in lines]
    if not rows or not rows[0] or len(rows[0]) > 128 or len(rows)*len(rows[0]) > 100000:
        return None
    if mode != "lines" and (len(rows[0]) < 2 or (len(rows) < 2 and mode != "html")):
        return None
    if any(len(r) != len(rows[0]) for r in rows):
        return None
    root = ET.Element("HistoricalDocument")
    body = ET.SubElement(ET.SubElement(root, "Page"), "Body")
    table = ET.SubElement(body, "Table", source={"|":"pipe","\t":"tabs",";":"semicolon"}.get(mode,mode))
    if mode in ("spaces","lines","|",";"):
        table.set("review", "required")
    for i, row in enumerate(rows):
        tr = ET.SubElement(table, "TableRow")
        for j, value in enumerate(row):
            td = ET.SubElement(tr, "TableCell")
            if (i,j) in headers:
                td.set("role","header")
            for part in value.split("\n"):
                ET.SubElement(td, "Line").text = part
    ET.indent(root)
    return serialize(root)


def corrected(raw):
    root = parse(raw)
    if tables(root):
        return raw
    if root is not None and tag(root) == "HistoricalDocument":
        if sum(tag(e) == "Page" for e in root.iter()) != 1:
            return raw
        lines = [e for e in root.iter() if tag(e) == "Line"]
        if not lines or any(len(e) for e in lines):
            return raw
        parents = [e for e in root.iter() if any(tag(c) == "Line" for c in e)]
        if len(parents) != 1 or any(tag(c) != "Line" for c in parents[0]):
            return raw
        xml = convert(transcript(raw))
        if not xml:
            return raw
        # Preserve source metadata and namespace for native and legacy records.
        parent = parents[0]
        if tag(parent) not in ("Body", "Page"):
            return raw
        replacement = tables(parse(xml))
        if len(replacement) != 1:
            return raw
        table = replacement[0]
        prefix = parent.tag[:-len(tag(parent))]
        for e in table.iter():
            e.tag = prefix + tag(e)
        parent[:] = [table]
        return serialize(root)
    return convert(raw) or raw
