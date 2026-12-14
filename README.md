# win-dual-gpu-orchestrator

![win-dual-gpu-orchestrator banner](docs/images/win-dual-gpu-orchestrator-banner.jpg)

[日本語 README](README.ja.md)

Windows Dual-GPU orchestration toolkit for heterogeneous WDDM GPU rigs (e.g., **RTX 5060 Ti 16GB `sm_120`** + **RTX 3080 10GB `sm_86`**).

It automates three complementary layers so your primary GPU stays 100% dedicated to games, VR, and 3D rendering while your secondary GPU handles encoding, frame generation, and local AI — and automatically unifies both GPUs into a single **2-GPU Pseudo-P2P/SI** pool for [Hakua / Strata](https://github.com/zapabob/Strata) when no game is running.

## What it configures

1. **Windows Global DirectX Optimization (`scripts/apply_windows_gpu_prefs.ps1`)**
   - Sets `HKCU:\Software\Microsoft\DirectX\UserGpuPreferences`:
     - `DirectXUserGlobalSettings = SwapEffectUpgradeEnable=1;VRROptimizeEnable=1;` (Windowed Game Optimizations + VRR for DX11/DX12 games and Lossless Scaling).
     - **Primary GPU (`GpuPreference=2;`)**: Auto-detects and assigns `VRChat.exe`, SteamVR (`vrcompositor.exe`, `vrserver.exe`), `VirtualDesktop.Streamer.exe`, and `blender.exe`.
     - **Secondary GPU (`GpuPreference=1;`)**: Auto-detects and offloads `obs64.exe` (Steam/standard OBS Studio) so NVENC encoding never competes with primary rendering.
   - Persists `CUDA_DEVICE_ORDER=PCI_BUS_ID` and Strata v0.11.22 anti-divergence guard defaults (`STRATA_PHOTON_KV=1`, `STRATA_HP_LIGHTCONE=1`, `STRATA_HP_RESIDUAL=1`, `STRATA_GDN_STRICT_FP32=1`).

2. **Lossless Scaling Dual-GPU Frame Generation Preset (`scripts/apply_lossless_dual_gpu.ps1`)**
   - Writes/updates `%LOCALAPPDATA%\Lossless Scaling\Settings.xml` with `PreferredGPU=NVIDIA GeForce RTX 3080` (configurable via `-SecondaryGpuName`), ready for Dual-GPU LSFG across all games once Lossless Scaling (Steam AppID `993090`) is installed.

3. **Game/VR/Blender-Aware 1-GPU ↔ 2-GPU Auto-Switcher (`src/win_dual_gpu_orchestrator/orchestrator.py`)**
   - Continuously watches running processes (`VRChat.exe`, `vrserver.exe`, `vrcompositor.exe`, `blender.exe`, and **any game launched from `\steamapps\common\`** while ignoring `steam.exe`, `obs64.exe`, overlays, etc.).
   - **Game / VR / Blender active (`gaming` / `vrchat` mode)**: Isolates local AI (`strata.exe`) to the secondary GPU (`CUDA_VISIBLE_DEVICES=1`) so the primary GPU keeps 100% VRAM headroom.
   - **Idle (`dual-p2p-si` mode)**: Launches Strata across both GPUs (`CUDA_VISIBLE_DEVICES=0,1`, `--layer-split auto --ple-io direct --vram-reserve-mib 1536`) for unified 2-GPU Pseudo-P2P/SI inference (e.g., 21.6 GiB usable VRAM, 267+ tok/s on Qwen4-35B-A3B).

4. **Header-only C++20 / CUDA 13.5 Pseudo-P2P, Pseudo-SI & Ampere `sm_86` Compat Library (`include/`)**
   - `include/strata/comm/win_pseudo_p2p_si.hpp`: Chunk-pipelined async D2H→H2D `PseudoP2PChannel` over portable page-locked staging rings (double-buffered CUDA Event sync, zero CPU spin-wait) + unified `PseudoSIFabric` VRAM/slot/layer mapper + Win32 `PCI_BUS_ID` environment propagation.
   - `include/strata/kernels/sm86_blackwell_compat.hpp`: Ampere `sm_86` NVFP4 / Blackwell compatibility layer for mixed-architecture `sm_120` + `sm_86` rigs.
   - Standalone `CMakeLists.txt` with CPU unit tests (`win_pseudo_p2p_si_cpu_test`, `sm86_blackwell_compat_test`) and live 2-GPU CUDA verification (`win_pseudo_p2p_si_cuda_test`).

## Build & Test C++20 / CUDA

```powershell
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCUDAToolkit_ROOT="C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5"
cmake --build build --parallel 6
ctest --test-dir build --output-on-failure -V
```

## Quick Start

```powershell
# 1. Apply Windows DirectX GPU preferences & user environment variables
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\apply_windows_gpu_prefs.ps1

# 2. Apply Lossless Scaling Dual-GPU preset (customize GPU name if needed)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\apply_lossless_dual_gpu.ps1 -SecondaryGpuName "NVIDIA GeForce RTX 3080"

# 3. Dry-run the auto-switcher
py -3 -m win_dual_gpu_orchestrator --mode auto --dry-run

# 4. Run continuous auto-switching watcher
.\scripts\launch_strata_auto_gpu.cmd
```

## Testing

```powershell
$env:PYTHONPATH = "src"
py -3 -m unittest discover -s tests -p "test_*.py" -v
```

## License

MIT — see [LICENSE](LICENSE).
