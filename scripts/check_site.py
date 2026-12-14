"""Check the static Pages bundle before packaging it."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class LocalLinks(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.page = page

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key not in {"href", "src", "poster"} or not value:
                continue
            url = urlsplit(value)
            if url.scheme or url.netloc or not url.path:
                continue
            target = (self.page.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(site) or not target.is_file():
                raise ValueError(f"{self.page}: invalid local asset {value}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("docs"))
    site = parser.parse_args().directory.resolve()
    if not (site / "index.html").is_file():
        raise ValueError(f"Missing Pages entry point in {site}")
    for path in site.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Pages bundle contains a symbolic link: {path}")
        if path.suffix == ".html":
            LocalLinks(path).feed(path.read_text())
