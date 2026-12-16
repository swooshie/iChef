"""Parse common receipt lines as text, without loading remote HTML resources."""
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from html.parser import HTMLParser
import re

from ichef.kitchen import Stock


class Lines(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.hidden = True
        if tag in ("br", "tr", "li", "p", "div"):
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.hidden = False
        if tag in ("tr", "li", "p", "div"):
            self.text.append("\n")
        if tag == "td":
            self.text.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)


def extract(text, day):
    items = []
    previous = ""
    for line in text.splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        line = re.sub(r"\s*\$[\d,.]+\s*$", "", line).strip()
        tail = re.fullmatch(r"(.*?)\s*(?:qty\.?|quantity|\s+x)\s*[:x-]?\s*(\d{1,4})", line, re.I)
        front = re.fullmatch(r"(?:qty[: ]*)?(\d{1,4})\s*[xX*]\s+(.+)", line)
        if tail:
            name, count = tail.groups()
            name = name.strip(" :-") or previous
        elif front:
            count, name = front.groups()
        else:
            previous = line
            continue
        previous = ""
        if re.match(r"^\$[\d,.]+(?:\s*/|$)", name):
            continue
        if 0 < len(name) <= 100 and int(count) and not re.search(
                r"@|https?:|\b(total|subtotal|shipping|tax|order|discount|delivery)\b", name, re.I):
            items.append(Stock(name=name, kind="grocery", amount=int(count),
                               unit="items", acquired=day))
    return items


def parse(raw, domain, received, owner=""):
    message = BytesParser(policy=policy.default).parsebytes(raw)
    host = parseaddr(str(message.get("From", "")))[1].lower().split("@")[-1]
    if host != domain and not host.endswith("." + domain):
        return None
    if domain == "walmart.com" and re.search(
        r"\border update\b|\bsubstitutions?\b", str(message.get("Subject", "")), re.I
    ):
        return None
    for subtype in ("plain", "html"):
        part = message.get_body(preferencelist=(subtype,))
        if not part:
            continue
        body = part.get_content()
        if subtype == "html":
            parser = Lines()
            parser.feed(body)
            body = "".join(parser.text)
        text = str(message.get("Subject", "")) + "\n" + body
        order = re.search(r"\border\s*(?:number|no\.?|id|#)\s*[:#-]?\s*([a-z0-9-]{5,})", text, re.I)
        day = received
        stamp = re.search(r"(?:order date|purchased on)\s*:?\s*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})", text, re.I)
        if stamp:
            try:
                day = datetime.strptime(stamp[1], "%m/%d/%Y" if "/" in stamp[1] else "%Y-%m-%d").date()
            except ValueError:
                pass
        items = extract(body, day)
        if items:
            match = owner.casefold() in " ".join(text.split()).casefold() if owner else None
            return items, order[1].lower() if order else None, match
    return None
