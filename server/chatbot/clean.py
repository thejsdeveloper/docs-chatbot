import re

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:\s*['\"]?(.*?)['\"]?\s*$", re.MULTILINE)
COMPONENT_LINE = re.compile(r"^\s*</?[A-Z][\w.]*(\s[^<>]*)?/?>\s*$")
HEADING_ANCHOR = re.compile(r"\s*\{/\*.*?\*/\}")
INLINE_TAG = re.compile(r"</?(CodeStep|MathI|Math)\b[^>]*>")
BLANK_RUNS = re.compile(r"\n{3,}")


def split_frontmatter(text: str) -> tuple[str, str]:
    match = FRONTMATTER.match(text)
    if not match:
        return "", text
    title = TITLE.search(match.group(1))
    return (title.group(1) if title else ""), text[match.end() :]


def clean_mdx(text: str) -> str:
    kept = []
    in_code = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            kept.append(line)
            continue
        if in_code:
            kept.append(line)
            continue
        if COMPONENT_LINE.match(line):
            continue
        line = HEADING_ANCHOR.sub("", line)
        kept.append(INLINE_TAG.sub("", line))
    return BLANK_RUNS.sub("\n\n", "\n".join(kept)).strip()
