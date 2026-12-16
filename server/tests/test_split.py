from langchain_core.documents import Document

from chatbot.split import split_sections

PAGE = """Intro.

## Reference

### useState

Text.

```python
## not a heading, it is inside a code block
```

## Usage

Last."""


def sections():
    return split_sections(Document(PAGE, metadata={"source": "x.md"}))


def test_one_section_per_heading_with_body():
    assert [s.metadata.get("h2") for s in sections()] == [None, "Reference", "Usage"]


def test_heading_only_lines_join_the_next_section():
    reference = sections()[1]
    assert reference.page_content.startswith("## Reference\n\n### useState")
    assert reference.metadata["h3"] == "useState"


def test_new_h2_clears_the_old_h3_and_keeps_page_metadata():
    usage = sections()[2]
    assert "h3" not in usage.metadata
    assert usage.metadata["source"] == "x.md"
