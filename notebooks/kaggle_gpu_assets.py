"""Standalone Kaggle (2x T4) / Colab GPU notebook script for ACE-Step 1.5 & Wan 2.2 TI2V-5B.

Upload outputs/music/acestep_job.json, outputs/wan_clips/wan22_job.json, and outputs/keyframes/*.png
to your Kaggle dataset or working directory, run this script on a GPU T4 session, and download
the generated outputs/music/cand_*.wav and outputs/wan_clips/shot_*.mp4 back into the repo.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def generate_acestep_candidates(job_path: Path, out_dir: Path) -> None:
    """Generate 3 instrumental ACE-Step 1.5 candidates and log timings."""
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    spec = json.loads(job_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)

    dit = AceStepHandler()
    llm = LLMHandler()
    dit.initialize_service(project_root=".", config_path="acestep-v15-turbo", device="cuda")
    llm.initialize(checkpoint_dir="./checkpoints", lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cuda")

    import dataclasses
    param_fields = {f.name for f in dataclasses.fields(GenerationParams)}
    logs = []
    for cand in spec["candidates"]:
        t0 = time.perf_counter()
        raw_kwargs = {
            "caption": spec["caption"],
            "instrumental": True,
            "bpm": int(spec["bpm"]),
            "keyscale": spec["key"],
            "duration": float(spec["duration_sec"]),
            "seed": int(cand["seed"]),
        }
        params = GenerationParams(**{k: v for k, v in raw_kwargs.items() if k in param_fields})
        cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[int(cand["seed"])], audio_format="wav")
        res = generate_music(dit, llm, params, cfg, save_dir=str(out_dir))
        dt = time.perf_counter() - t0
        if res.success and res.audios:
            src = Path(res.audios[0]["path"])
            dst = out_dir / f"{cand['id']}.wav"
            src.replace(dst)
        logs.append({"id": cand["id"], "seed": cand["seed"], "latency_sec": round(dt, 2), "success": res.success})
    (out_dir / "acestep_kaggle_log.json").write_text(json.dumps(logs, indent=2), encoding="utf-8")


def generate_wan22_clips(job_path: Path, wan_repo_dir: Path, ckpt_dir: Path, out_dir: Path) -> None:
    """Run Wan 2.2 TI2V-5B image-to-video with T4-safe offloading flags."""
    spec = json.loads(job_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    logs = []
    for item in spec["shots"]:
        sid = item["shot_id"]
        t0 = time.perf_counter()
        out_mp4 = out_dir / f"{sid}.mp4"
        cmd = [
            "python",
            str(wan_repo_dir / "generate.py"),
            "--task",
            "ti2v-5B",
            "--size",
            "832*480",
            "--ckpt_dir",
            str(ckpt_dir),
            "--image",
            item["keyframe"],
            "--prompt",
            item["motion_prompt"],
            "--offload_model",
            "True",
            "--convert_model_dtype",
            "--t5_cpu",
            "--frame_num",
            "81",
            "--base_seed",
            str(item["seed"]),
            "--save_file",
            str(out_mp4),
        ]
        proc = subprocess.run(cmd, check=False)
        dt = time.perf_counter() - t0
        logs.append({"shot_id": sid, "seed": item["seed"], "latency_sec": round(dt, 2), "returncode": proc.returncode})
    (out_dir / "wan22_kaggle_log.json").write_text(json.dumps(logs, indent=2), encoding="utf-8")


if __name__ == "__main__":
    print("Run generate_acestep_candidates(...) or generate_wan22_clips(...) inside Kaggle/Colab GPU.")
