"""ClipForge CLI: Autonomous Code-to-Shorts & Diff Carousel generator."""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import List

from clipforge.video_builder import CarouselSlide, VideoBuilder, parse_unified_diff


def main():
    parser = argparse.ArgumentParser(
        prog="clipforge",
        description="Autonomous code-to-vertical-shorts video generator for YouTube Shorts, Reels, and TikTok."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    render_parser = subparsers.add_parser("render", help="Render code snippet into vertical 9:16 video")
    render_parser.add_argument("file", help="Path to Python or code file")
    render_parser.add_argument("-o", "--output", default="short.mp4", help="Output MP4 file path")
    render_parser.add_argument("--gif", action="store_true", help="Also generate an animated GIF preview")
    render_parser.add_argument("--title", default="⚡ PYTHON SPEED RUN", help="Hook title displayed at top")
    render_parser.add_argument("--caption", default="Follow @Rishabhraj06 for tech tips", help="Bottom caption")
    render_parser.add_argument("--duration", type=float, default=6.0, help="Video duration in seconds")
    render_parser.add_argument("--fps", type=int, default=15, help="Video frames per second")

    car_parser = subparsers.add_parser("carousel", help="Render multi-file code or git diff carousel with YouTube chapters")
    car_parser.add_argument("files", nargs="*", help="Multiple code files for carousel slides")
    car_parser.add_argument("--diff-file", help="Path to unified .diff/.patch file")
    car_parser.add_argument("--git-diff", action="store_true", help="Read current repository `git diff`")
    car_parser.add_argument("-o", "--output", default="carousel.mp4", help="Output MP4 file path")
    car_parser.add_argument("--gif", action="store_true", help="Also generate an animated GIF preview")
    car_parser.add_argument("--chapters-out", help="Write YouTube timestamp chapters to file")
    car_parser.add_argument("--title", default="CODE DIFF REEL", help="Hook title displayed at top")
    car_parser.add_argument("--caption", default="Follow @Rishabhraj06 for tech tips", help="Bottom caption")
    car_parser.add_argument("--slide-duration", type=float, default=3.0, help="Seconds per slide")
    car_parser.add_argument("--fps", type=int, default=15, help="Video frames per second")

    args = parser.parse_args()

    if args.command == "render":
        file_path = Path(args.file)
        if not file_path.exists():
            print(f"[Error] Target code file not found: {file_path}", file=sys.stderr)
            sys.exit(1)

        code_text = file_path.read_text(encoding="utf-8").strip()
        out_mp4 = Path(args.output).resolve()
        out_gif = out_mp4.with_suffix(".gif") if args.gif else None

        print(f"🎬 [ClipForge] Rendering vertical short for {file_path.name} ({len(code_text)} chars) ...")
        VideoBuilder.render_short(
            code_text=code_text,
            output_mp4=out_mp4,
            output_gif=out_gif,
            title=args.title,
            caption=args.caption,
            fps=args.fps,
            duration_sec=args.duration,
            filename=file_path.name,
        )
        print(f"🎉 [ClipForge] Successfully exported -> {out_mp4}")
        if out_gif:
            print(f"🎉 [ClipForge] Exported GIF preview  -> {out_gif}")
        return

    slides: List[CarouselSlide] = []
    if args.diff_file:
        diff_path = Path(args.diff_file)
        if not diff_path.exists():
            print(f"[Error] Diff file not found: {diff_path}", file=sys.stderr)
            sys.exit(1)
        slides.extend(parse_unified_diff(diff_path.read_text(encoding="utf-8")))
    elif args.git_diff:
        proc = subprocess.run(["git", "diff"], capture_output=True, text=True, check=False)
        slides.extend(parse_unified_diff(proc.stdout))
    else:
        for raw_f in args.files:
            fp = Path(raw_f)
            if not fp.exists():
                print(f"[Error] File not found: {fp}", file=sys.stderr)
                sys.exit(1)
            slides.append(CarouselSlide(filename=fp.name, code_text=fp.read_text(encoding="utf-8").strip()))

    if not slides:
        print("[Error] No slides or diff hunks found to render.", file=sys.stderr)
        sys.exit(1)

    out_mp4 = Path(args.output).resolve()
    out_gif = out_mp4.with_suffix(".gif") if args.gif else None
    result = VideoBuilder.render_carousel(
        slides=slides,
        output_mp4=out_mp4,
        output_gif=out_gif,
        title=args.title,
        caption=args.caption,
        fps=args.fps,
        slide_duration_sec=args.slide_duration,
    )
    print(f"🎉 [ClipForge] Carousel exported -> {out_mp4}")
    print("YouTube Chapters:\n" + str(result["youtube_chapters_text"]))
    if args.chapters_out:
        Path(args.chapters_out).write_text(str(result["youtube_chapters_text"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
