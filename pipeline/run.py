"""One-command CLI entrypoint for the Heritage Short pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from pipeline import OUTPUTS_DIR, STORYBOARD_PATH
from pipeline.assemble import assemble_full_films, assemble_radio_cut
from pipeline.keyframes import run_keyframes_stage
from pipeline.music import run_music_stage
from pipeline.narration import run_narration_stage
from pipeline.script import run_script_stage
from pipeline.shots import run_shots_stage
from pipeline.telemetry import RunLogger


def main(argv: list[str] | None = None) -> int:
    """Run all or selected pipeline stages around storyboard.json."""
    parser = argparse.ArgumentParser(description="Heritage Short reproducible film pipeline")
    parser.add_argument("--mode", choices=("radio", "full"), default="full")
    parser.add_argument(
        "--stage",
        choices=("all", "script", "narration", "keyframes", "music", "shots", "assemble"),
        default="all",
    )
    parser.add_argument("--storyboard", type=Path, default=STORYBOARD_PATH)
    parser.add_argument("--outputs", type=Path, default=OUTPUTS_DIR)
    parser.add_argument("--provider", choices=("addis_ai", "gemini"), default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    logger = RunLogger()

    if args.stage in ("all", "script"):
        run_script_stage(args.storyboard, args.outputs)

    if args.stage in ("all", "narration"):
        run_narration_stage(
            storyboard_path=args.storyboard,
            outputs_dir=args.outputs,
            provider_override=args.provider,
            dry_run=args.dry_run,
            logger=logger,
        )

    if args.mode == "full" or args.stage in ("keyframes", "music", "shots"):
        if args.stage in ("all", "keyframes"):
            run_keyframes_stage(
                storyboard_path=args.storyboard,
                outputs_dir=args.outputs,
                dry_run=args.dry_run,
                logger=logger,
            )

        if args.stage in ("all", "music"):
            run_music_stage(
                storyboard_path=args.storyboard,
                outputs_dir=args.outputs,
                dry_run=args.dry_run,
                logger=logger,
            )

        if args.stage in ("all", "shots"):
            run_shots_stage(
                storyboard_path=args.storyboard,
                outputs_dir=args.outputs,
                dry_run=args.dry_run,
                logger=logger,
            )

    if args.stage in ("all", "assemble") and not args.dry_run:
        if args.mode == "radio":
            assemble_radio_cut(storyboard_path=args.storyboard, outputs_dir=args.outputs)
        else:
            assemble_full_films(storyboard_path=args.storyboard, outputs_dir=args.outputs)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
