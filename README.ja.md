# win-dual-gpu-orchestrator

![win-dual-gpu-orchestrator バナー](docs/images/win-dual-gpu-orchestrator-banner.jpg)

[English README](README.md)

Windows の異種 2-GPU 構成（例: **RTX 5060 Ti 16GB `sm_120`** + **RTX 3080 10GB `sm_86`**）を、普段のゲーム・VRChat・3D 描画・配信・ローカル AI で無駄なく使い切るためのオーケストレーションツール群です。

## 収録機能

1. **Windows グローバル DirectX 最適化 (`scripts/apply_windows_gpu_prefs.ps1`)**
   - `HKCU:\Software\Microsoft\DirectX\UserGpuPreferences` に以下を自動適用：
     - `DirectXUserGlobalSettings = SwapEffectUpgradeEnable=1;VRROptimizeEnable=1;`（ウィンドウゲームの最適化・VRR 有効化）
     - **メイン GPU 固定 (`GpuPreference=2;`)**: `VRChat.exe`, SteamVR (`vrcompositor.exe`, `vrserver.exe`), `VirtualDesktop.Streamer.exe`, `blender.exe`
     - **サブ GPU 分離 (`GpuPreference=1;`)**: `obs64.exe`（OBS Studio のエンコード負荷をサブ GPU へ逃がし、ゲーム描画と競合させない）
   - ユーザー環境変数に `CUDA_DEVICE_ORDER=PCI_BUS_ID` および [Hakua / Strata](https://github.com/zapabob/Strata) v0.11.22 の発散防止ガード既定値を恒久設定。

2. **Lossless Scaling Dual-GPU フレーム生成プリセット (`scripts/apply_lossless_dual_gpu.ps1`)**
   - `%LOCALAPPDATA%\Lossless Scaling\Settings.xml` に `PreferredGPU=NVIDIA GeForce RTX 3080` を設定（Steam AppID `993090` 導入後、全ゲームでメイン GPU 描画 → サブ GPU フレーム生成が可能）。

3. **全 Steam ゲーム・VRChat・Blender 自動検知 1-GPU ↔ 2-GPU 切替 (`src/win_dual_gpu_orchestrator/orchestrator.py`)**
   - `VRChat.exe`, SteamVR, `blender.exe` および `\steamapps\common\` 配下から起動した任意のゲームを自動検知（`steam.exe`, `obs64.exe`, オーバーレイ等は除外）。
   - **ゲーム・VR・Blender 起動中**: AI 側を自動でサブ GPU（`CUDA_VISIBLE_DEVICES=1`）へ退避し、メイン GPU の VRAM を 100% 確保。
   - **非起動時**: 自動で **2-GPU Pseudo-P2P/SI 統合モード**（`CUDA_VISIBLE_DEVICES=0,1`, `--layer-split auto --ple-io direct --vram-reserve-mib 1536`）へ復帰。

4. **C++20 / CUDA 13.5 疑似 P2P・疑似 SI & Ampere `sm_86` 互換ライブラリ (`include/`)**
   - `include/strata/comm/win_pseudo_p2p_si.hpp`: ポータブル Pinned Host ステージングリング上の非同期チャンクパイプライン D2H→H2D 転送（`PseudoP2PChannel`、ダブルバッファ CUDA Event 同期・ゼロ CPU スピンウェイト）、異種 GPU 統合 VRAM/スロットマッパー（`PseudoSIFabric`）、Win32 `PCI_BUS_ID` 環境ブロック伝播。
   - `include/strata/kernels/sm86_blackwell_compat.hpp`: `sm_120` + `sm_86` 混在環境向け Ampere NVFP4 / Blackwell 互換層。
   - 単体 `CMakeLists.txt` により CPU 単体テスト＋実機 2-GPU CUDA ライブ検証（`win_pseudo_p2p_si_cuda_test`）を直接ビルド・実行可能。

## C++20 / CUDA ビルド＆テスト

```powershell
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCUDAToolkit_ROOT="C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5"
cmake --build build --parallel 6
ctest --test-dir build --output-on-failure -V
```

## クイックスタート

```powershell
# 1. Windows GPU 優先設定・環境変数を適用
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\apply_windows_gpu_prefs.ps1

# 2. Lossless Scaling Dual-GPU プリセットを適用
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\apply_lossless_dual_gpu.ps1

# 3. ドライラン確認
$env:PYTHONPATH = "src"
py -3 -m win_dual_gpu_orchestrator --mode auto --dry-run

# 4. 常駐自動切替を起動
.\scripts\launch_strata_auto_gpu.cmd
```

## ライセンス

MIT ([LICENSE](LICENSE))
