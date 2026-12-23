from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import classify_changes as cc


class ChangeClassifierTests(unittest.TestCase):
    def test_cache_checkout_repair_requires_unreal_runtime_proof(self):
        result = cc.classify_paths(["scripts/ci/materialize_unreal_cache_inputs.py"])
        self.assertTrue(result.ue_code)
        self.assertTrue(result.unreal_runtime)
        self.assertFalse(result.unreal_compile)
        self.assertEqual(result.unreal_execution_class, "runtime")

    def test_gitattributes_policy_change_requires_unreal_reproof(self):
        # Attribute changes must not strand an older green Windows cache.
        result = cc.classify_paths([".gitattributes"])
        self.assertTrue(result.ci)
        self.assertTrue(result.ue_code)
        self.assertFalse(result.unreal_compile)
        self.assertTrue(result.unreal_runtime)
        self.assertEqual(result.unreal_execution_class, "runtime")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            attrs = root / ".gitattributes"
            attrs.write_text("* text=auto\n", encoding="utf-8")
            compile_before = cc.unreal_compile_fingerprint(root)
            proof_before = cc.unreal_proof_fingerprint(root)
            attrs.write_text("* text=auto\n*.cs text eol=lf\n", encoding="utf-8")
            self.assertEqual(compile_before, cc.unreal_compile_fingerprint(root))
            self.assertNotEqual(proof_before, cc.unreal_proof_fingerprint(root))

    def test_terrain_data_policy_and_memory_require_render(self):
        for path in (
            "worldgen/terrain/benchmarks/sa_calobra/sa_calobra_8x8km_mdt50cm_epsg25831.tif",
            "worldgen/terrain/benchmarks/sa_calobra/terrain_import_profile.json",
            "worldgen/terrain/adaptive_terrain_policy.json",
            "worldgen/terrain/verified_terrain_cases.json",
            "scripts/ue/Invoke-YacsRegionTerrainImport.ps1",
            "scripts/ue/prepare_region_terrain_map.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(cc.classify_embark_terrain_proof([path]), "render")

    def test_docs_only_is_lightweight(self):
        result = cc.classify_paths(["README.md", "docs/ci/PROJECT_WORKFLOW.md"])
        self.assertTrue(result.docs_only)
        self.assertTrue(result.docs)
        self.assertFalse(result.python)
        self.assertFalse(result.cpp)
        self.assertFalse(result.assets)
        self.assertFalse(result.ue_code)
        self.assertFalse(result.security_base)
        self.assertFalse(result.asset_full)
        self.assertEqual(result.ci_cost_class, "light")

    def test_python_change_routes_python_security_only(self):
        result = cc.classify_paths(["physics_reference/src/cycling_physics/model.py"])
        self.assertTrue(result.python)
        self.assertTrue(result.security_base)
        self.assertFalse(result.cpp)
        self.assertFalse(result.assets)
        self.assertFalse(result.ue_code)
        self.assertEqual(result.ci_cost_class, "standard")

    def test_cpp_routes_cpp_and_code_only_unreal(self):
        result = cc.classify_paths(
            ["Source/YetAnotherCyclingSim/Private/CyclingForces.cpp"]
        )
        self.assertTrue(result.cpp)
        self.assertTrue(result.ue_code)
        self.assertTrue(result.unreal_compile)
        self.assertTrue(result.unreal_runtime)
        self.assertEqual(result.unreal_execution_class, "compile")
        self.assertTrue(result.security_base)
        self.assertEqual(result.ci_cost_class, "heavy")

    def test_build_cs_and_target_cs_route_unreal(self):
        result = cc.classify_paths(
            [
                "Source/YetAnotherCyclingSim/YetAnotherCyclingSim.Build.cs",
                "Source/YetAnotherCyclingSimEditor.Target.cs",
            ]
        )
        self.assertTrue(result.cpp)
        self.assertTrue(result.ue_code)

    def test_critical_config_routes_unreal(self):
        result = cc.classify_paths(["Config/DefaultEngine.ini"])
        self.assertTrue(result.ue_code)
        self.assertFalse(result.unreal_compile)
        self.assertTrue(result.unreal_runtime)
        self.assertEqual(result.unreal_execution_class, "runtime")
        self.assertFalse(result.assets)

    def test_uproject_routes_unreal(self):
        result = cc.classify_paths(["YetAnotherCyclingSim.uproject"])
        self.assertTrue(result.ue_code)
        self.assertTrue(result.unreal_compile)
        self.assertTrue(result.unreal_runtime)

    def test_asset_only_stays_out_of_cpp_and_python(self):
        result = cc.classify_paths(
            [
                "Content/Prototype/Maps/L_CyclingTest.umap",
                "Content/Prototype/Routes/BP_StraightTestRoute.uasset",
            ]
        )
        self.assertTrue(result.assets)
        self.assertTrue(result.asset_only)
        self.assertFalse(result.cpp)
        self.assertFalse(result.python)
        self.assertFalse(result.ue_code)
        self.assertFalse(result.security_base)
        self.assertTrue(result.asset_full)
        self.assertEqual(result.unreal_execution_class, "runtime")
        self.assertEqual(result.ci_cost_class, "heavy")

    def test_regular_asset_does_not_force_full_unreal(self):
        result = cc.classify_paths(
            ["Content/Prototype/Routes/BP_StraightTestRoute.uasset"]
        )
        self.assertTrue(result.assets)
        self.assertTrue(result.asset_only)
        self.assertFalse(result.asset_full)
        self.assertEqual(result.unreal_execution_class, "static")
        self.assertEqual(result.ci_cost_class, "standard")

    def test_yacs_worldgen_pcg_asset_forces_full_validation(self):
        result = cc.classify_paths(["Content/YACS/WorldGen/PCG/PCG_Valley.uasset"])
        self.assertTrue(result.assets)
        self.assertTrue(result.asset_only)
        self.assertTrue(result.asset_full)
        self.assertTrue(result.stage3g_authoring)

    def test_frozen_prototype_compatibility_keeps_regression_without_authoring(self):
        for path in (
            "Source/YetAnotherCyclingSim/Private/Cycling/Stage3PrototypeTerrainActor.cpp",
            "Source/YetAnotherCyclingSim/Public/Cycling/Stage3PrototypeTerrainActor.h",
            "Source/YetAnotherCyclingSim/Private/Tests/Stage3PrototypeTerrain.spec.cpp",
            ".github/workflows/reusable-stage3g-full.yml",
        ):
            with self.subTest(path=path):
                result = cc.classify_paths([path])
                self.assertTrue(result.asset_full)
                self.assertFalse(result.stage3g_authoring)
                self.assertEqual(result.ci_cost_class, "heavy")

    def test_legacy_authored_inputs_still_require_full_authoring(self):
        for path in (
            "Content/Prototype/Environment/Stage3G/M_Forest.uasset",
            "Content/Prototype/Maps/L_CyclingTest.umap",
            "Content/YACS/WorldGen/PCG/PCG_RouteExclusion.uasset",
            "worldgen/specs/stage3g_alpine_reference.worldspec.yml",
            "scripts/ue/Invoke-YacsStage3GAuthoring.ps1",
            "scripts/ue/stage3g_author_world.py",
            "scripts/ue/stage3g_author_materials.py",
            "Source/YetAnotherCyclingSim/Private/Editor/CyclingStage3RouteSetupCommandlet.cpp",
        ):
            with self.subTest(path=path):
                result = cc.classify_paths([path])
                self.assertTrue(result.asset_full)
                self.assertTrue(result.stage3g_authoring)

    def test_sa_calobra_changes_do_not_author_the_legacy_world(self):
        result = cc.classify_paths(
            [
                "scripts/ue/sa_calobra_saved_material_consumer.py",
                "Content/Generated/YACS/SaCalobra/WholeMapPreparation/M_SaCalobraWholeMapPreparation.uasset",
                "Source/YetAnotherCyclingSim/Private/Cycling/Stage3PrototypeTerrainActor.cpp",
                ".github/workflows/reusable-stage3g-full.yml",
            ]
        )
        self.assertTrue(result.unreal_compile)
        self.assertTrue(result.asset_full)
        self.assertFalse(result.stage3g_authoring)

    def test_mixed_legacy_asset_and_compatibility_changes_keep_full_authoring(self):
        result = cc.classify_paths(
            [
                "Source/YetAnotherCyclingSim/Private/Cycling/Stage3PrototypeTerrainActor.cpp",
                "Content/Prototype/Environment/Stage3G/M_Forest.uasset",
            ]
        )
        self.assertTrue(result.stage3g_authoring)

    def test_new_sa_calobra_pcg_asset_does_not_select_legacy_authoring(self):
        result = cc.classify_paths(
            ["Content/YACS/WorldGen/PCG/PCG_SaCalobraForest.uasset"]
        )
        self.assertTrue(result.asset_full)
        self.assertFalse(result.stage3g_authoring)

    def test_stage3g_source_and_tooling_force_full_validation(self):
        for path in (
            "Source/YetAnotherCyclingSim/Private/Cycling/Stage3PrototypeTerrainActor.cpp",
            "scripts/ue/Invoke-YacsStage3GAuthoring.ps1",
            "worldgen/specs/stage3g_alpine_reference.worldspec.yml",
            ".github/workflows/reusable-stage3g-full.yml",
        ):
            with self.subTest(path=path):
                self.assertTrue(cc.classify_paths([path]).asset_full)

    def test_asset_full_ue_tooling_is_heavy_without_code_build(self):
        result = cc.classify_paths(["scripts/ue/Invoke-YacsStage3GAuthoring.ps1"])
        self.assertTrue(result.ue_tooling)
        self.assertTrue(result.asset_full)
        self.assertFalse(result.ue_code)
        self.assertEqual(result.ci_cost_class, "heavy")

    def test_code_plus_assets_routes_both(self):
        result = cc.classify_paths(
            [
                "Source/YetAnotherCyclingSim/Private/CyclingForces.cpp",
                "Content/Prototype/Maps/L_CyclingTest.umap",
            ]
        )
        self.assertTrue(result.cpp)
        self.assertTrue(result.ue_code)
        self.assertTrue(result.assets)
        self.assertFalse(result.asset_only)

    def test_plugin_cpp_routes_cpp_and_unreal(self):
        result = cc.classify_paths(
            ["Plugins/YacsTools/Source/YacsTools/Private/YacsTools.cpp"]
        )
        self.assertTrue(result.cpp)
        self.assertTrue(result.ue_code)
        self.assertEqual(result.ci_cost_class, "heavy")

    def test_github_workflow_routes_ci_without_unreal_by_default(self):
        result = cc.classify_paths([".github/workflows/scorecard.yml"])
        self.assertTrue(result.ci)
        self.assertFalse(result.ue_code)

    def test_reusable_unreal_workflow_routes_unreal(self):
        result = cc.classify_paths([".github/workflows/reusable-unreal.yml"])
        self.assertTrue(result.ci)
        self.assertTrue(result.ue_code)

    def test_ci_python_script_routes_python_and_ci(self):
        result = cc.classify_paths(["scripts/ci/project_automation.py"])
        self.assertTrue(result.python)
        self.assertTrue(result.ci)

    def test_proof_only_ue_script_routes_tooling_without_unreal_build(self):
        result = cc.classify_paths(
            ["scripts/ue/Invoke-YacsPassoGiauHairpinCorridorProof.ps1"]
        )
        self.assertTrue(result.ue_tooling)
        self.assertTrue(result.ci)
        self.assertFalse(result.ue_code)
        self.assertEqual(result.ci_cost_class, "standard")

    def test_editor_authoring_python_routes_python_and_tooling_without_unreal_build(
        self,
    ):
        result = cc.classify_paths(["scripts/ue/stage3g_capture_passo_giau_road.py"])
        self.assertTrue(result.python)
        self.assertTrue(result.ci)
        self.assertTrue(result.ue_tooling)
        self.assertFalse(result.ue_code)
        self.assertEqual(result.ci_cost_class, "standard")

    def test_build_orchestration_routes_compile(self):
        for path in (
            "scripts/ue/Invoke-YacsProof.ps1",
            "scripts/ue/Preflight-YacsProof.ps1",
            "scripts/ci/Invoke-YacsUnrealCi.ps1",
            "scripts/ci/Resolve-YacsUnrealBuildEnvironment.ps1",
            "scripts/ci/Resolve-YacsUnrealEngine.ps1",
            ".github/workflows/reusable-unreal.yml",
        ):
            with self.subTest(path=path):
                result = cc.classify_paths([path])
                self.assertTrue(result.ue_code)
                self.assertTrue(result.unreal_compile)
                self.assertTrue(result.unreal_runtime)
                self.assertEqual(result.unreal_execution_class, "compile")
                self.assertEqual(result.ci_cost_class, "heavy")

    def test_unreal_lane_support_tooling_routes_runtime_without_compile(self):
        for path in (
            "scripts/ci/Release-YacsUnrealWorkspaceLocks.ps1",
            "scripts/ci/Resolve-YacsUnrealCiCache.ps1",
            "scripts/ci/Test-YacsCodeOnlyCheckout.ps1",
        ):
            with self.subTest(path=path):
                result = cc.classify_paths([path])
                self.assertTrue(result.ue_code)
                self.assertFalse(result.unreal_compile)
                self.assertTrue(result.unreal_runtime)
                self.assertEqual(result.unreal_execution_class, "runtime")
                self.assertEqual(result.ci_cost_class, "heavy")

    def test_manual_unreal_workflow_is_ci_not_automatic_code_build(self):
        result = cc.classify_paths([".github/workflows/manual-unreal.yml"])
        self.assertTrue(result.ci)
        self.assertFalse(result.ue_code)
        self.assertEqual(result.ci_cost_class, "standard")

    def test_unknown_path_is_explicit_and_security_conservative(self):
        result = cc.classify_paths(["Experimental/new-format.xyz"])
        self.assertTrue(result.unknown)
        self.assertTrue(result.security_base)
        self.assertFalse(result.ue_code)
        self.assertFalse(result.docs_only)
        self.assertFalse(result.asset_only)
        self.assertEqual(result.ci_cost_class, "standard")

    def test_unknown_runtime_sensitive_path_fails_closed_to_unreal(self):
        result = cc.classify_paths(["Plugins/YacsTools/Resources/runtime.payload"])
        self.assertTrue(result.unknown)
        self.assertTrue(result.ue_code)
        self.assertTrue(result.unreal_compile)
        self.assertTrue(result.unreal_runtime)
        self.assertTrue(result.security_base)
        self.assertEqual(result.ci_cost_class, "heavy")

    def test_empty_change_set_fails_closed_as_unknown(self):
        result = cc.classify_paths([])
        self.assertTrue(result.unknown)
        self.assertTrue(result.security_base)

    def test_full_static_does_not_auto_schedule_unreal(self):
        result = cc.full_static_classification()
        self.assertTrue(result.python)
        self.assertTrue(result.cpp)
        self.assertFalse(result.assets)
        self.assertTrue(result.ci)
        self.assertFalse(result.ue_code)
        self.assertFalse(result.unreal_compile)
        self.assertFalse(result.unreal_runtime)
        self.assertFalse(result.asset_full)

    def test_unreal_fingerprints_separate_compile_from_runtime_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Source/Module").mkdir(parents=True)
            (root / "Config").mkdir(parents=True)
            (root / "YetAnotherCyclingSim.uproject").write_text(
                '{"FileVersion": 3, "EngineAssociation": "5.8"}\n',
                encoding="utf-8",
            )
            source = root / "Source/Module/Test.cpp"
            source.write_text("int x = 1;\n", encoding="utf-8")
            config = root / "Config/DefaultEngine.ini"
            config.write_text("[SystemSettings]\nr.Test=1\n", encoding="utf-8")

            compile_v1 = cc.unreal_compile_fingerprint(root)
            proof_v1 = cc.unreal_proof_fingerprint(root)

            config.write_text("[SystemSettings]\nr.Test=2\n", encoding="utf-8")
            self.assertEqual(compile_v1, cc.unreal_compile_fingerprint(root))
            self.assertNotEqual(proof_v1, cc.unreal_proof_fingerprint(root))

            source.write_text("int x = 2;\n", encoding="utf-8")
            self.assertNotEqual(compile_v1, cc.unreal_compile_fingerprint(root))

    def test_unknown_runtime_input_changes_compile_fingerprint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Build").mkdir(parents=True)
            (root / "YetAnotherCyclingSim.uproject").write_text(
                '{"FileVersion": 3, "EngineAssociation": "5.8"}\n',
                encoding="utf-8",
            )
            unknown = root / "Build/custom.runtime"
            unknown.write_text("v1\n", encoding="utf-8")
            first = cc.unreal_compile_fingerprint(root)
            unknown.write_text("v2\n", encoding="utf-8")
            self.assertNotEqual(first, cc.unreal_compile_fingerprint(root))

    def test_warm_plugin_build_outputs_are_not_compile_fingerprint_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "YetAnotherCyclingSim.uproject"
            project.write_text('{"FileVersion": 3}\n', encoding="utf-8")
            plugin = root / "Plugins/RoadForge"
            source = plugin / "Source/RoadForge/RoadForge.Build.cs"
            source.parent.mkdir(parents=True)
            source.write_text("public class RoadForge {}\n", encoding="utf-8")
            manifest = plugin / "RoadForge.uplugin"
            manifest.write_text('{"Version": 1}\n', encoding="utf-8")
            baseline = cc.unreal_compile_fingerprint(root)
            baseline_proof = cc.unreal_proof_fingerprint(root)

            binaries = plugin / "Binaries/Win64"
            intermediates = plugin / "Intermediate/Build/Win64"
            binaries.mkdir(parents=True)
            intermediates.mkdir(parents=True)
            dll = binaries / "UnrealEditor-RoadForge.dll"
            obj = intermediates / "RoadForge.obj"
            dll.write_bytes(b"compiled-v1")
            obj.write_bytes(b"generated-v1")
            self.assertEqual(baseline, cc.unreal_compile_fingerprint(root))
            self.assertEqual(baseline_proof, cc.unreal_proof_fingerprint(root))
            dll.write_bytes(b"compiled-v2")
            obj.write_bytes(b"generated-v2")
            self.assertEqual(baseline, cc.unreal_compile_fingerprint(root))
            self.assertEqual(baseline_proof, cc.unreal_proof_fingerprint(root))

            source.write_text("public class RoadForgeV2 {}\n", encoding="utf-8")
            self.assertNotEqual(baseline, cc.unreal_compile_fingerprint(root))
            self.assertTrue(
                cc._is_generated_unreal_plugin_output(
                    "Plugins/RoadForge/Binaries/Win64/UnrealEditor-RoadForge.dll"
                )
            )
            self.assertTrue(
                cc._is_generated_unreal_plugin_output(
                    "Plugins/RoadForge/Intermediate/Build/Win64/RoadForge.obj"
                )
            )
            self.assertFalse(
                cc._is_generated_unreal_plugin_output(
                    "Plugins/RoadForge/RoadForge.uplugin"
                )
            )

    def test_unknown_non_generated_plugin_input_remains_compilation_sensitive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "YetAnotherCyclingSim.uproject").write_text(
                '{"FileVersion": 3}\n', encoding="utf-8"
            )
            unknown = root / "Plugins/RoadForge/Resources/custom.runtime"
            unknown.parent.mkdir(parents=True)
            unknown.write_bytes(b"one")
            before = cc.unreal_compile_fingerprint(root)
            unknown.write_bytes(b"two")
            self.assertNotEqual(before, cc.unreal_compile_fingerprint(root))

    def test_embark_terrain_proof_modes(self):
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                ["scripts/ci/test_embark_terrain_pipeline_contract.py"]
            ),
            "cheap",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                ["scripts/geometry/local_terrain_skin.py"]
            ),
            "render",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                ["scripts/ue/stage3g_capture_sp638_local_corridor.py"]
            ),
            "render",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(["Config/DefaultEngine.ini"]),
            "render",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                ["Source/YetAnotherCyclingSimEditor/Private/PCG/Test.cpp"]
            ),
            "heavy",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                [".github/workflows/passo-giau-embark-terrain.yml"]
            ),
            "heavy",
        )
        self.assertEqual(
            cc.classify_embark_terrain_proof(
                ["scripts/ci/Resolve-YacsUnrealBuildEnvironment.ps1"]
            ),
            "heavy",
        )
        self.assertEqual(cc.classify_embark_terrain_proof([]), "heavy")

    def test_embark_compile_fingerprint_is_stable_and_source_sensitive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Source/Module").mkdir(parents=True)
            (root / "worldgen/embark/pcgex").mkdir(parents=True)
            (root / "YetAnotherCyclingSim.uproject").write_text(
                '{"FileVersion": 3}\n', encoding="utf-8"
            )
            (root / "Source/Module/Module.Build.cs").write_text(
                "build-v1\n", encoding="utf-8"
            )
            source = root / "Source/Module/Test.cpp"
            source.write_text("int x = 1;\n", encoding="utf-8")
            (root / "worldgen/embark/pcgex/passo_giau_corridor.json").write_text(
                '{"pcgex":{"engine_version":"5.8.0","commit":"abc"}}\n',
                encoding="utf-8",
            )

            first = cc.embark_terrain_compile_fingerprint(root)
            second = cc.embark_terrain_compile_fingerprint(root)
            self.assertEqual(first, second)

            source.write_text("int x = 2;\n", encoding="utf-8")
            self.assertNotEqual(
                first,
                cc.embark_terrain_compile_fingerprint(root),
            )

    def test_main_emits_github_outputs_for_worldgen_pcg(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths_file = root / "paths.txt"
            output_file = root / "github-output.txt"
            paths_file.write_text(
                "Content/YACS/WorldGen/PCG/PCG_Valley.uasset\n",
                encoding="utf-8",
            )

            result = cc.main(
                [
                    "--paths-file",
                    str(paths_file),
                    "--github-output",
                    str(output_file),
                ]
            )

            self.assertEqual(result, 0)
            emitted = output_file.read_text(encoding="utf-8")
            self.assertIn("assets=true\n", emitted)
            self.assertIn("asset_full=true\n", emitted)
            self.assertIn("stage3g_authoring=true\n", emitted)
            self.assertIn("ue_tooling=false\n", emitted)
            self.assertIn("ci_cost_class=heavy\n", emitted)
            self.assertIn("base_sha=PATHS_FILE\n", emitted)
            self.assertIn("head_sha=PATHS_FILE\n", emitted)


class UeMcpSecurityBaselineTests(unittest.TestCase):
    """tools/ue-mcp must be scanned without selecting any other lane."""

    OTHER_LANES = ("python", "cpp", "ci", "ue_code", "asset_full", "unknown")

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid"]
            + ["-c", "commit.gpgsign=false", "-C", self.root, *arguments],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def classify(self, before: dict[str, str], after: dict[str, str]):
        """Commit two trees and classify the real git diff between them."""
        with tempfile.TemporaryDirectory() as directory:
            self.root = directory
            self.git("init", "-q")
            commits = []
            for tree in (before, after):
                self.git("rm", "-rq", "--ignore-unmatch", ".")
                for name, content in tree.items():
                    path = Path(directory) / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content, encoding="utf-8")
                self.git("add", "-A")
                self.git("commit", "-q", "--allow-empty", "-m", "tree")
                commits.append(self.git("rev-parse", "HEAD"))
            previous = os.getcwd()
            os.chdir(directory)
            try:
                return cc.classify_git_changes(*commits)
            finally:
                os.chdir(previous)

    def assert_security_only(self, result: cc.Classification) -> None:
        self.assertTrue(result.security_base)
        for lane in self.OTHER_LANES:
            self.assertFalse(getattr(result, lane), lane)
        self.assertEqual(result.unreal_execution_class, "static")
        self.assertNotEqual(result.ci_cost_class, "heavy")

    def test_dependency_and_tool_code_changes_are_scanned(self):
        for path in (
            "tools/ue-mcp/package.json",
            "tools/ue-mcp/package-lock.json",
            "tools/ue-mcp/guards/YacsTextureGuard.js",
        ):
            with self.subTest(path=path):
                self.assert_security_only(cc.classify_paths([path]))

    def test_documentation_only_change_is_not_scanned(self):
        for paths in (
            ["tools/ue-mcp/README.md"],
            ["docs/ROADMAP.md", "tools/ue-mcp/README.md"],
        ):
            with self.subTest(paths=paths):
                self.assertFalse(cc.classify_paths(paths).security_base)

    def test_documentation_does_not_hide_a_dependency_change(self):
        self.assert_security_only(
            cc.classify_paths(["docs/ROADMAP.md", "tools/ue-mcp/package-lock.json"])
        )

    def test_deleted_file_is_scanned(self):
        keep = {"docs/a.md": "a\n"}
        paths, result = self.classify(
            {**keep, "tools/ue-mcp/package.json": "{}\n"}, keep
        )
        self.assertEqual(paths, ["tools/ue-mcp/package.json"])
        self.assert_security_only(result)

    def test_file_moved_into_ue_mcp_is_scanned(self):
        text = "line\n" * 30
        paths, result = self.classify(
            {"docs/tool.js": text}, {"tools/ue-mcp/tool.js": text}
        )
        self.assertEqual(paths, ["tools/ue-mcp/tool.js"])
        self.assert_security_only(result)

    def test_file_moved_out_of_ue_mcp_is_scanned(self):
        text = "line\n" * 30
        paths, result = self.classify(
            {"tools/ue-mcp/tool.js": text}, {"docs/tool.js": text}
        )
        self.assertEqual(paths, ["docs/tool.js"])
        self.assert_security_only(result)
        self.assertTrue(result.docs_only)

    def test_documentation_moved_out_of_ue_mcp_is_not_scanned(self):
        text = "line\n" * 30
        _, result = self.classify(
            {"tools/ue-mcp/NOTES.md": text}, {"docs/NOTES.md": text}
        )
        self.assertFalse(result.security_base)

    def test_internal_flag_is_not_an_output(self):
        result = cc.classify_paths(["tools/ue-mcp/package.json"])
        self.assertTrue(result.security_only)
        self.assertNotIn("security_only", result.outputs())


class HostedConfigurationRoutingTests(unittest.TestCase):
    def test_policy_and_world_inputs_run_contracts_without_compilation(self):
        for path in (
            ".gumball/proof-broker.json",
            ".gumball/world-proof-policy.json",
            "worldgen/terrain/adaptive_terrain_policy.json",
            "worldgen/assets/catalog.json",
            "worldgen/terrain/benchmarks/sa_calobra/baseline.json",
        ):
            with self.subTest(path=path):
                result = cc.classify_paths([path])
                self.assertTrue(result.ci)
                self.assertFalse(result.ue_code)
                self.assertFalse(result.unreal_compile)

    def test_documentation_in_worldgen_stays_light(self):
        result = cc.classify_paths(["worldgen/terrain/benchmarks/sa_calobra/README.md"])
        self.assertTrue(result.docs_only)


if __name__ == "__main__":
    unittest.main()
