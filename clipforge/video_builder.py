"""FFmpeg video compilation engine."""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from clipforge.frame_engine import FrameEngine


@dataclass
class CarouselSlide:
    filename: str
    code_text: str
    is_diff: bool = False
    chapter_title: Optional[str] = None


def parse_unified_diff(diff_text: str) -> List[CarouselSlide]:
    """Split a multi-file unified git diff into per-file CarouselSlide objects."""
    slides: List[CarouselSlide] = []
    chunks = re.split(r"(?=^diff --git )", diff_text.strip(), flags=re.MULTILINE)
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        m_file = re.search(r"^\+\+\+\s+(?:b/)?(.+)$", chunk, flags=re.MULTILINE)
        if not m_file:
            m_file = re.search(r"^diff --git a/\S+\s+b/(\S+)", chunk, flags=re.MULTILINE)
        fname = Path(m_file.group(1).strip()).name if m_file else "changes.diff"
        # Trim noisy git index metadata lines while keeping hunks & +/- changes
        body_lines = [
            ln
            for ln in chunk.splitlines()
            if not ln.startswith(("diff --git ", "index ", "--- ", "+++ "))
        ]
        slides.append(
            CarouselSlide(
                filename=fname,
                code_text="\n".join(body_lines).strip() or chunk,
                is_diff=True,
                chapter_title=f"Diff: {fname}",
            )
        )
    return slides


def format_youtube_chapters(slides: List[CarouselSlide], slide_duration_sec: float) -> Tuple[List[Dict[str, object]], str]:
    """Build YouTube description timestamp chapters (00:00 Label) for carousel slides."""
    chapters: List[Dict[str, object]] = []
    lines: List[str] = []
    for idx, slide in enumerate(slides):
        start_sec = int(round(idx * slide_duration_sec))
        mins, secs = divmod(start_sec, 60)
        ts = f"{mins:02d}:{secs:02d}"
        label = slide.chapter_title or slide.filename
        chapters.append({"timestamp": ts, "start_sec": start_sec, "label": label})
        lines.append(f"{ts} {label}")
    return chapters, "\n".join(lines)


class VideoBuilder:
    """Builds MP4 and GIF short videos from code typing animation or diff carousels."""

    @staticmethod
    def _compile_ffmpeg(temp_dir: Path, output_mp4: Path, output_gif: Optional[Path], fps: int, width: int) -> None:
        cmd_mp4 = [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(temp_dir / "f_%04d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "22", str(output_mp4),
        ]
        subprocess.run(cmd_mp4, check=True)
        if output_gif:
            cmd_gif = [
                "ffmpeg", "-y", "-i", str(output_mp4),
                "-vf", f"fps=10,scale={width // 2}:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=64[p];[s1][p]paletteuse=dither=bayer",
                str(output_gif),
            ]
            subprocess.run(cmd_gif, check=True)

    @classmethod
    def render_short(
        cls,
        code_text: str,
        output_mp4: Path,
        output_gif: Optional[Path] = None,
        title: str = "⚡ PYTHON SPEED RUN",
        caption: str = "Follow @Rishabhraj06 for dev tips",
        fps: int = 15,
        duration_sec: float = 6.0,
        resolution: tuple = (720, 1280),
        filename: str = "main.py",
    ):
        engine = FrameEngine(width=resolution[0], height=resolution[1])
        temp_dir = Path(output_mp4).parent / ".temp_clipforge_frames"
        temp_dir.mkdir(parents=True, exist_ok=True)

        total_frames = max(1, int(fps * duration_sec))
        total_chars = len(code_text)
        type_frames = max(1, int(total_frames * 0.65))

        for f_idx in range(total_frames):
            chars = int((f_idx / type_frames) * total_chars) if f_idx < type_frames else total_chars
            frame = engine.render_frame(
                full_code=code_text,
                chars_revealed=chars,
                title=title,
                caption=caption,
                progress_pct=f_idx / total_frames,
                wave_phase=f_idx * 0.35,
                filename=filename,
            )
            frame.save(temp_dir / f"f_{f_idx:04d}.png")

        cls._compile_ffmpeg(temp_dir, output_mp4, output_gif, fps, resolution[0])
        shutil.rmtree(temp_dir, ignore_errors=True)

    @classmethod
    def render_carousel(
        cls,
        slides: List[CarouselSlide],
        output_mp4: Path,
        output_gif: Optional[Path] = None,
        title: str = "DIFF CAROUSEL",
        caption: str = "Follow @Rishabhraj06 for dev tips",
        fps: int = 15,
        slide_duration_sec: float = 3.0,
        resolution: tuple = (720, 1280),
    ) -> Dict[str, object]:
        """Render a multi-slide code/diff carousel and return YouTube chapter timestamps."""
        if not slides:
            raise ValueError("Carousel requires at least one slide.")

        engine = FrameEngine(width=resolution[0], height=resolution[1])
        temp_dir = Path(output_mp4).parent / ".temp_clipforge_frames"
        temp_dir.mkdir(parents=True, exist_ok=True)

        frames_per_slide = max(1, int(fps * slide_duration_sec))
        total_frames = frames_per_slide * len(slides)
        global_idx = 0

        for s_idx, slide in enumerate(slides, start=1):
            type_frames = max(1, int(frames_per_slide * 0.65))
            total_chars = len(slide.code_text)
            badge = f"{s_idx}/{len(slides)}"
            for local_idx in range(frames_per_slide):
                chars = int((local_idx / type_frames) * total_chars) if local_idx < type_frames else total_chars
                frame = engine.render_frame(
                    full_code=slide.code_text,
                    chars_revealed=chars,
                    title=title,
                    caption=caption,
                    progress_pct=global_idx / total_frames,
                    wave_phase=global_idx * 0.35,
                    filename=slide.filename,
                    slide_badge=badge,
                    is_diff=slide.is_diff,
                )
                frame.save(temp_dir / f"f_{global_idx:04d}.png")
                global_idx += 1

        cls._compile_ffmpeg(temp_dir, output_mp4, output_gif, fps, resolution[0])
        shutil.rmtree(temp_dir, ignore_errors=True)

        chapters, chapters_text = format_youtube_chapters(slides, slide_duration_sec)
        return {
            "output_mp4": str(output_mp4),
            "output_gif": str(output_gif) if output_gif else None,
            "slides_count": len(slides),
            "total_duration_sec": round(len(slides) * slide_duration_sec, 2),
            "chapters": chapters,
            "youtube_chapters_text": chapters_text,
        }
