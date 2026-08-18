from __future__ import annotations

import re
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from server_recette_contract import CANONICAL_LAYERS, SKILL_VERSION, TAG_LAYERS  # noqa: E402
from server_recette_report import SHEET_ORDER  # noqa: E402


class SkillIntegrityTests(unittest.TestCase):
    def test_version_identity_is_consistent(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        metadata = (ROOT / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertEqual("gtm-server-recette", project["project"]["name"])
        self.assertEqual(SKILL_VERSION, project["project"]["version"])
        self.assertIn("name: gtm-server-recette", skill)
        self.assertIn(f"Version: `{SKILL_VERSION}`", skill)
        self.assertIn('display_name: "GTM Server Recette"', metadata)
        self.assertIn("$gtm-server-recette", metadata)

    def test_documented_layer_contract_matches_executable_contract(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        canonical_block = skill.split("For every executed case record", 1)[1].split(
            "Layers 1-10", 1
        )[0]
        tag_block = skill.split("For every in-scope server tag record", 1)[1].split(
            "Bind every tag row", 1
        )[0]
        pattern = re.compile(r"^\d+\. `([^`]+)`$", re.MULTILINE)
        self.assertEqual(list(CANONICAL_LAYERS), pattern.findall(canonical_block))
        self.assertEqual(list(TAG_LAYERS), pattern.findall(tag_block))

    def test_documented_workbook_order_matches_builder(self):
        reference = (ROOT / "references/03-judgement/workbook-architecture.md").read_text(
            encoding="utf-8"
        )
        block = reference.split("The workbook contains these sheets in order:", 1)[1].split(
            "`Summary` lists", 1
        )[0]
        documented = re.findall(r"^\d+\. `([^`]+)`$", block, re.MULTILINE)
        self.assertEqual(list(SHEET_ORDER), documented)

    def test_all_local_markdown_links_resolve(self):
        link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
        broken = []
        for markdown in ROOT.rglob("*.md"):
            text = markdown.read_text(encoding="utf-8")
            for target in link_pattern.findall(text):
                if target.startswith(("http://", "https://", "#")):
                    continue
                path_text = target.split("#", 1)[0]
                if path_text and not (markdown.parent / path_text).resolve().exists():
                    broken.append(f"{markdown.relative_to(ROOT)} -> {target}")
        self.assertEqual([], broken)

    def test_server_executable_surface_has_no_client_workflow(self):
        code = "\n".join(
            path.read_text(encoding="utf-8")
            for directory in (ROOT / "scripts", ROOT / "tests")
            for path in directory.rglob("*.py")
            if path.name not in {"check_release.py", "test_skill_integrity.py"}
        )
        for term in (
            "dataLayer",
            "browser_network",
            "Tag Assistant",
        ):
            self.assertNotIn(term, code)


if __name__ == "__main__":
    unittest.main()
