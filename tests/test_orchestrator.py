"""Unit tests for win_dual_gpu_orchestrator."""

from __future__ import annotations

from pathlib import Path
import unittest

from win_dual_gpu_orchestrator import orchestrator as orch


class OrchestratorTests(unittest.TestCase):
    def test_auto_mode_switches_on_game_vr_or_blender(self) -> None:
        self.assertEqual(orch.select_mode("auto", []), "dual-p2p-si")
        self.assertEqual(orch.select_mode("auto", ["VRChat.exe"]), "gaming")
        self.assertEqual(orch.select_mode("auto", ["blender.exe"]), "gaming")
        self.assertEqual(orch.select_mode("auto", ["DyingLightGame.exe"]), "gaming")
        self.assertEqual(orch.select_mode("vrchat", []), "gaming")
        self.assertEqual(orch.select_mode("gaming", []), "gaming")
        self.assertEqual(orch.select_mode("dual-p2p-si", ["VRChat.exe"]), "dual-p2p-si")

    def test_parse_process_csv_detects_steam_games_and_ignores_obs(self) -> None:
        sample_csv = "\n".join([
            '"Name","ExecutablePath"',
            '"steam.exe","C:\\Program Files (x86)\\Steam\\steam.exe"',
            '"obs64.exe","C:\\Program Files (x86)\\Steam\\steamapps\\common\\OBS Studio\\bin\\64bit\\obs64.exe"',
            '"XSOverlay.exe","C:\\Program Files (x86)\\Steam\\steamapps\\common\\XSOverlay_Beta\\XSOverlay.exe"',
            '"DyingLightGame.exe","C:\\Program Files (x86)\\Steam\\steamapps\\common\\Dying Light\\DyingLightGame.exe"',
            '"blender.exe","C:\\Program Files (x86)\\Steam\\steamapps\\common\\Blender\\blender.exe"',
        ])
        detected = orch.parse_process_csv(sample_csv)
        self.assertEqual(detected, ["DyingLightGame.exe", "blender.exe"])

    def test_env_isolates_secondary_gpu_in_gaming_and_unifies_in_dual_mode(self) -> None:
        env_game = orch.build_strata_env({}, "gaming")
        self.assertEqual(env_game["CUDA_DEVICE_ORDER"], "PCI_BUS_ID")
        self.assertEqual(env_game["CUDA_VISIBLE_DEVICES"], "1")
        self.assertEqual(env_game["STRATA_GDN_STRICT_FP32"], "1")

        env_dual = orch.build_strata_env({}, "dual-p2p-si")
        self.assertEqual(env_dual["CUDA_VISIBLE_DEVICES"], "0,1")
        self.assertEqual(env_dual["STRATA_PHOTON_KV"], "1")
        self.assertEqual(env_dual["STRATA_HP_LIGHTCONE"], "1")
        self.assertEqual(env_dual["STRATA_HP_RESIDUAL"], "1")

    def test_command_builder_sets_layer_split_only_in_dual_mode(self) -> None:
        cmd_dual = orch.build_strata_command(
            Path("strata.exe"),
            Path("model.gguf"),
            Path("ple.gguf"),
            "dual-p2p-si",
            "127.0.0.1",
            18501,
            131072,
        )
        self.assertIn("--layer-split", cmd_dual)
        self.assertIn("auto", cmd_dual)
        self.assertIn("1536", cmd_dual)
        self.assertIn("--ple", cmd_dual)

        cmd_game = orch.build_strata_command(
            Path("strata.exe"),
            Path("model.gguf"),
            None,
            "gaming",
            "127.0.0.1",
            18501,
            131072,
        )
        self.assertNotIn("--layer-split", cmd_game)
        self.assertNotIn("--ple", cmd_game)
        self.assertIn("--gpu", cmd_game)


if __name__ == "__main__":
    unittest.main()
