from pathlib import Path

from chatbot.loader import ReactDocsLoader, page_url


def test_page_url():
    assert page_url(Path("learn/index.md")) == "https://react.dev/learn"


def test_loader_skips_folders_and_falls_back_to_file_name(tmp_path):
    (tmp_path / "learn").mkdir()
    (tmp_path / "community").mkdir()
    (tmp_path / "learn" / "state.md").write_text("---\nmeta: x\n---\n\nState.")
    (tmp_path / "community" / "team.md").write_text("Team.")

    docs = ReactDocsLoader(tmp_path).load()

    assert len(docs) == 1
    assert docs[0].metadata == {
        "source": "learn/state.md",
        "title": "state",
        "url": "https://react.dev/learn/state",
    }
