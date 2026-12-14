"""Game/VR/Blender-aware 1-GPU / 2-GPU Pseudo-P2P/SI orchestrator for Windows Dual-GPU rigs.

Modes:
- gaming (alias: vrchat): isolates local AI workloads to the secondary GPU
  (CUDA_VISIBLE_DEVICES=1) so the primary GPU keeps 100% VRAM headroom for games, VR, or Blender.
- dual-p2p-si: runs Strata across both GPUs (CUDA_VISIBLE_DEVICES=0,1) via Windows-native
  Pseudo-P2P/SI (--layer-split auto --ple-io direct).
"""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Mapping, Sequence

LOGGER = logging.getLogger("win_dual_gpu_orchestrator")

FOREGROUND_GPU_PROCESS_NAMES: tuple[str, ...] = (
    "VRChat.exe",
    "vrserver.exe",
    "vrcompositor.exe",
    "blender.exe",
)
STEAM_IGNORED_IMAGES: frozenset[str] = frozenset({
    "steam.exe",
    "steamwebhelper.exe",
    "obs64.exe",
    "obs-browser-page.exe",
    "xsoverlay.exe",
})


def default_engine_candidates() -> list[Path]:
    """Return candidate paths for the installed Strata v0.11.22 Q4 Lite executable."""
    candidates: list[Path] = []
    env_exe = os.environ.get("STRATA_ENGINE_EXE")
    if env_exe:
        candidates.append(Path(env_exe))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(
            Path(local_app_data)
            / "Strata/components/shapes/q4_lite/engine/0.11.22-windows-x86_64-cuda-cuda13/strata.exe"
        )
    candidates.append(
        Path(r"H:\Strata\components\shapes\q4_lite\engine\0.11.22-windows-x86_64-cuda-cuda13\strata.exe")
    )
    return candidates


def parse_process_csv(csv_text: str) -> list[str]:
    """Extract active game, VR, or 3D rendering process names from Win32_Process CSV output."""
    found: list[str] = []
    lower_targets = {name.lower(): name for name in FOREGROUND_GPU_PROCESS_NAMES}
    for line in csv_text.splitlines()[1:]:
        parts = [p.strip().strip('"') for p in line.split(",", 1)]
        if not parts or not parts[0]:
            continue
        name = parts[0]
        exe_path = parts[1].lower() if len(parts) > 1 else ""
        lname = name.lower()
        if lname in lower_targets:
            if lower_targets[lname] not in found:
                found.append(lower_targets[lname])
        elif (
            "\\steamapps\\common\\" in exe_path
            and lname not in STEAM_IGNORED_IMAGES
            and name not in found
        ):
            found.append(name)
    return found


def detect_running_foreground_gpu_processes() -> list[str]:
    """Query Windows processes and return active VRChat, SteamVR, Blender, or Steam games."""
    try:
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | Select-Object Name, ExecutablePath | ConvertTo-Csv -NoTypeInformation",
            ],
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        LOGGER.warning("Failed to query Win32_Process: %s", exc)
        return []
    return parse_process_csv(out)


def select_mode(requested_mode: str, active_gpu_apps: Sequence[str]) -> str:
    """Resolve effective mode ('gaming' or 'dual-p2p-si')."""
    if requested_mode in ("gaming", "vrchat"):
        return "gaming"
    if requested_mode == "dual-p2p-si":
        return "dual-p2p-si"
    if requested_mode != "auto":
        raise ValueError(f"Unsupported mode: {requested_mode}")
    return "gaming" if active_gpu_apps else "dual-p2p-si"


def resolve_engine_exe(preferred: Path | None = None) -> Path:
    """Pick an installed Strata Q4 Lite executable."""
    candidates = ([preferred] if preferred is not None else []) + default_engine_candidates()
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(f"Strata engine not found in: {candidates}")


def resolve_ple_path(preferred: Path | None = None) -> Path | None:
    """Resolve optional Qwen4 n-gram PLE path (prefers BF16 over IQ4_NL when present)."""
    candidates: list[Path] = []
    if preferred is not None:
        candidates.append(preferred)
    env_ple = os.environ.get("STRATA_PLE_PATH")
    if env_ple:
        candidates.append(Path(env_ple))
    candidates.extend([
        Path(r"H:\Strata\models\qwen4-gsq-rco-iq3s\ngram\Qwen4-35B-A3B-ngram-BF16.gguf"),
        Path(r"H:\Strata\models\qwen4-gsq-rco-iq3s\ngram\Qwen4-35B-A3B-ngram-IQ4_NL.gguf"),
    ])
    for path in candidates:
        if path.is_file():
            return path
    return None


def build_strata_env(
    base_env: Mapping[str, str],
    mode: str,
    primary_gpu: str = "0",
    secondary_gpu: str = "1",
) -> dict[str, str]:
    """Build process environment with PCI_BUS_ID ordering and v0.11.22 guard defaults."""
    env = dict(base_env)
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    env["STRATA_PHOTON_KV"] = "1"
    env["STRATA_HP_LIGHTCONE"] = "1"
    env["STRATA_HP_RESIDUAL"] = "1"
    env["STRATA_GDN_STRICT_FP32"] = "1"
    if mode in ("gaming", "vrchat"):
        env["CUDA_VISIBLE_DEVICES"] = secondary_gpu
    else:
        env["CUDA_VISIBLE_DEVICES"] = f"{primary_gpu},{secondary_gpu}"
    return env


def build_strata_command(
    engine_exe: Path,
    model_path: Path,
    ple_path: Path | None,
    mode: str,
    host: str,
    port: int,
    context: int,
) -> list[str]:
    """Build Strata serve command line for 1-GPU isolation or 2-GPU Pseudo-P2P/SI."""
    cmd = [
        str(engine_exe),
        "serve",
        str(model_path),
        "--host",
        host,
        "--port",
        str(port),
        "--context",
        str(context),
    ]
    if ple_path is not None:
        cmd.extend(["--ple", str(ple_path), "--ple-io", "direct"])
    if mode == "dual-p2p-si":
        cmd.extend(["--layer-split", "auto", "--vram-reserve-mib", "1536"])
    else:
        cmd.extend(["--gpu", "0", "--vram-reserve-mib", "1024"])
    return cmd


def run_watch_loop(args: argparse.Namespace) -> int:
    """Supervise Strata and switch automatically when games, VR, or Blender start/stop."""
    engine_exe = resolve_engine_exe(args.engine)
    ple_path = resolve_ple_path(args.ple)
    model_path = args.model
    if not model_path.is_file():
        raise FileNotFoundError(f"Model file not found: {model_path}")

    current_mode: str | None = None
    proc: subprocess.Popen[bytes] | None = None
    try:
        while True:
            active_apps = detect_running_foreground_gpu_processes()
            desired_mode = select_mode(args.mode, active_apps)
            if desired_mode != current_mode or (proc is not None and proc.poll() is not None):
                if proc is not None and proc.poll() is None:
                    LOGGER.info(
                        "Foreground GPU state changed (%s -> %s, active=%s); restarting Strata...",
                        current_mode,
                        desired_mode,
                        active_apps,
                    )
                    proc.terminate()
                    try:
                        proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)

                env = build_strata_env(
                    os.environ,
                    desired_mode,
                    primary_gpu=args.primary_gpu,
                    secondary_gpu=args.secondary_gpu,
                )
                cmd = build_strata_command(
                    engine_exe=engine_exe,
                    model_path=model_path,
                    ple_path=ple_path,
                    mode=desired_mode,
                    host=args.host,
                    port=args.port,
                    context=args.context,
                )
                LOGGER.info(
                    "Starting Strata mode=%s CUDA_VISIBLE_DEVICES=%s cmd=%s",
                    desired_mode,
                    env["CUDA_VISIBLE_DEVICES"],
                    " ".join(cmd),
                )
                if args.dry_run:
                    return 0
                proc = subprocess.Popen(cmd, env=env)
                current_mode = desired_mode

            if not args.watch:
                return proc.wait() if proc is not None else 0
            time.sleep(args.poll_seconds)
    except KeyboardInterrupt:
        LOGGER.info("Orchestrator interrupted; shutting down Strata.")
        if proc is not None and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
        return 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    default_model = os.environ.get(
        "STRATA_MODEL_PATH",
        r"H:\Strata\models\huihui-qwen4-jp-iq4nl\Huihui-Qwen4-35B-A3B-abliterated-JP-UD-IQ4_NL-trunk40.gguf",
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("auto", "gaming", "vrchat", "dual-p2p-si"),
        default="auto",
    )
    parser.add_argument("--watch", action="store_true", help="Continuously switch on game/VR start/stop")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--primary-gpu", default="0")
    parser.add_argument("--secondary-gpu", default="1")
    parser.add_argument("--engine", type=Path, default=None)
    parser.add_argument("--model", type=Path, default=Path(default_model))
    parser.add_argument("--ple", type=Path, default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18501)
    parser.add_argument("--context", type=int, default=131072)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    args = parse_args(argv)
    return run_watch_loop(args)


if __name__ == "__main__":
    sys.exit(main())
