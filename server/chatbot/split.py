from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

HEADINGS = {"## ": "h2", "### ": "h3"}

by_size = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=150)


def split_sections(doc: Document) -> list[Document]:
    sections: list[Document] = []
    headings: dict[str, str] = {}
    lines: list[str] = []
    in_code = False

    def has_body() -> bool:
        return any(line.strip() and not line.startswith("#") for line in lines)

    def close_section() -> None:
        if has_body():
            text = "\n".join(lines).strip()
            sections.append(Document(text, metadata={**doc.metadata, **headings}))
        lines.clear()

    for line in doc.page_content.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        marker = next((m for m in HEADINGS if line.startswith(m)), None)
        if marker and not in_code and has_body():
            close_section()
        if marker and not in_code:
            if marker == "## ":
                headings.pop("h3", None)
            headings[HEADINGS[marker]] = line[len(marker) :].strip()
        lines.append(line)
    close_section()
    return sections


def split_documents(docs: list[Document]) -> list[Document]:
    sections = [section for doc in docs for section in split_sections(doc)]
    return by_size.split_documents(sections)
