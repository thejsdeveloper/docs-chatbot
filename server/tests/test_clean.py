from chatbot.clean import clean_mdx, split_frontmatter


def test_frontmatter_title_is_read_and_removed():
    title, body = split_frontmatter("---\ntitle: useState\n---\n\nBody.")
    assert title == "useState"
    assert body.strip() == "Body."


def test_component_lines_go_and_code_stays():
    text = "<Intro>\n\nHello.\n\n</Intro>\n\n```js\n<App />\n```"
    assert clean_mdx(text) == "Hello.\n\n```js\n<App />\n```"


def test_heading_anchor_and_inline_tags_are_removed():
    text = "## Usage {/*usage*/}\n\nEvery <CodeStep step={2}>reactive value</CodeStep>."
    assert clean_mdx(text) == "## Usage\n\nEvery reactive value."
