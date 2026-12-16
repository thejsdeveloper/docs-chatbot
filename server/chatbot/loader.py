from collections.abc import Iterator
from pathlib import Path

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from chatbot.clean import clean_mdx, split_frontmatter

SKIP = {"community", "errors"}


def page_url(relative: Path) -> str:
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "index":
        parts.pop()
    return "https://react.dev/" + "/".join(parts)


class ReactDocsLoader(BaseLoader):
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def lazy_load(self) -> Iterator[Document]:
        for path in sorted(self.root.rglob("*.md")):
            relative = path.relative_to(self.root)
            if relative.parts[0] in SKIP:
                continue
            title, body = split_frontmatter(path.read_text(encoding="utf-8"))
            yield Document(
                page_content=clean_mdx(body),
                metadata={
                    "source": relative.as_posix(),
                    "title": title or path.stem,
                    "url": page_url(relative),
                },
            )
