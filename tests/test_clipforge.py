"""Unit tests for ClipForge syntax styler and frame rendering engine."""

import pytest
from pathlib import Path
from PIL import Image
from clipforge.cli import main as cli_main
from clipforge.syntax_styler import SyntaxStyler
from clipforge.frame_engine import FrameEngine
from clipforge.video_builder import CarouselSlide, VideoBuilder, format_youtube_chapters, parse_unified_diff


SAMPLE_CODE = """
def quick_sort(arr: list) -> list:
    if len(arr) <= 1:
        return arr
    pivot = arr[0]
    return [x for x in arr[1:] if x < pivot] + [pivot] + [x for x in arr[1:] if x >= pivot]
"""


def test_syntax_styler_keywords():
    line = "def calculate_tax(amount: float) -> float:"
    tokens = SyntaxStyler.tokenize_line(line)
    texts = [t.text for t in tokens]
    assert "def" in texts
    
    def_token = next(t for t in tokens if t.text == "def")
    assert def_token.color == SyntaxStyler.THEME["keyword"]


def test_syntax_styler_comments():
    line = "x = 42 # Lucky number"
    tokens = SyntaxStyler.tokenize_line(line)
    comment_token = next((t for t in tokens if "#" in t.text), None)
    assert comment_token is not None
    assert comment_token.color == SyntaxStyler.THEME["comment"]


def test_frame_engine_dimensions():
    engine = FrameEngine(width=360, height=640)
    img = engine.render_frame(
        full_code=SAMPLE_CODE,
        chars_revealed=40,
        title="TEST RUN",
        caption="Unit Test Caption",
        progress_pct=0.5,
        wave_phase=1.0
    )
    assert isinstance(img, Image.Image)
    assert img.size == (360, 640)


def test_parse_unified_diff_and_youtube_chapters():
    sample_diff = (
        "diff --git a/auth.py b/auth.py\n"
        "index 111..222 100644\n"
        "--- a/auth.py\n"
        "+++ b/auth.py\n"
        "@@ -1,2 +1,3 @@\n"
        " def login():\n"
        "-    return False\n"
        "+    return True\n"
        "diff --git a/api.py b/api.py\n"
        "--- a/api.py\n"
        "+++ b/api.py\n"
        "@@ -4,1 +4,2 @@\n"
        "+@app.get('/health')\n"
    )
    slides = parse_unified_diff(sample_diff)
    assert [s.filename for s in slides] == ["auth.py", "api.py"]
    assert all(s.is_diff for s in slides)

    chapters, txt = format_youtube_chapters(slides, slide_duration_sec=4.0)
    assert chapters[0]["timestamp"] == "00:00"
    assert chapters[1]["timestamp"] == "00:04"
    assert "00:00 Diff: auth.py\n00:04 Diff: api.py" == txt


def test_diff_frame_render_and_carousel_chapters_cli(tmp_path: Path, monkeypatch):
    engine = FrameEngine(width=360, height=640)
    img = engine.render_frame(
        full_code="@@ -1 +1 @@\n-old_call()\n+new_call()",
        chars_revealed=40,
        filename="auth.py",
        slide_badge="1/2",
        is_diff=True,
    )
    assert img.size == (360, 640)

    diff_file = tmp_path / "change.diff"
    diff_file.write_text(
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n",
        encoding="utf-8",
    )
    chapters_out = tmp_path / "chapters.txt"
    mp4_out = tmp_path / "out.mp4"

    # Mock ffmpeg compilation so CI runs cleanly without system ffmpeg binary requirement
    monkeypatch.setattr(VideoBuilder, "_compile_ffmpeg", staticmethod(lambda *a, **kw: mp4_out.write_bytes(b"mp4")))
    monkeypatch.setattr(
        "sys.argv",
        [
            "clipforge",
            "carousel",
            "--diff-file",
            str(diff_file),
            "-o",
            str(mp4_out),
            "--slide-duration",
            "3",
            "--fps",
            "2",
            "--chapters-out",
            str(chapters_out),
        ],
    )
    cli_main()
    assert mp4_out.exists()
    assert "00:00 Diff: app.py" in chapters_out.read_text(encoding="utf-8")
