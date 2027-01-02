import unittest
from pathlib import Path


class PackagingPortabilityTest(unittest.TestCase):
    def test_launchagent_template_contains_no_user_specific_home(self):
        root = Path(__file__).resolve().parents[1]
        template = (root / "ops" / "com.foursight.morning.plist").read_text(encoding="utf-8")
        self.assertNotIn("/Users/", template)
        self.assertIn("__RUNTIME__", template)
        self.assertIn("__PYTHON__", template)

    def test_python_package_exposes_native_desktop_entry_point(self):
        root = Path(__file__).resolve().parents[1]
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.5.0"', pyproject)
        self.assertIn('foursight-desktop = "foursight.desktop:main"', pyproject)
        self.assertIn('"PySide6>=6.6,<6.9"', pyproject)
        self.assertIn('"QtAwesome==1.4.2"', pyproject)
        self.assertIn('"pyqtgraph==0.13.7"', pyproject)

    def test_ci_builds_installable_desktop_artifacts_on_three_operating_systems(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        for runner in ("ubuntu-24.04", "windows-2022", "macos-15-intel"):
            self.assertIn(runner, workflow)
        self.assertIn("sudo apt-get install -y libegl1", workflow)
        self.assertIn("pyinstaller", workflow.lower())
        self.assertIn("upload-artifact", workflow.lower())
        self.assertIn("FOURSIGHT_DESKTOP_SMOKE_TEST", workflow)
        self.assertIn("tar -C dist -czf dist/4Sight-Linux.tar.gz 4Sight", workflow)
        self.assertIn("ditto -c -k --sequesterRsrc --keepParent", workflow)
        self.assertIn("Compress-Archive", workflow)
        self.assertIn("path: dist/4Sight-Linux.tar.gz", workflow)
        self.assertIn("- os: macos-15\n            artifact: 4Sight-macOS-AppleSilicon", workflow)
        self.assertIn("- os: macos-15-intel\n            artifact: 4Sight-macOS-Intel", workflow)
        self.assertIn("path: dist/${{ matrix.artifact }}.zip", workflow)
        self.assertIn("path: dist/4Sight-Windows.zip", workflow)
        self.assertNotIn("path: dist/4Sight\n", workflow)
        self.assertNotIn("path: dist/4Sight.app\n", workflow)

    def test_windows_and_macos_downloads_include_install_guides(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        windows = (root / "INSTALL_WINDOWS.md").read_text(encoding="utf-8")
        macos = (root / "docs" / "INSTALL_MACOS.md").read_text(encoding="utf-8")
        self.assertIn("SmartScreen", windows)
        self.assertIn("%APPDATA%\\4Sight", windows)
        self.assertIn("Control-클릭", macos)
        self.assertIn("Apple Developer ID 공증", macos)
        self.assertIn("Copy-Item INSTALL_WINDOWS.md dist/4Sight/INSTALL_WINDOWS.md", workflow)
        self.assertIn("docs/INSTALL_MACOS.md", workflow)
        self.assertIn("4Sight-macOS/INSTALL_MACOS.md", workflow)

    def test_pyinstaller_spec_is_native_and_includes_package_data(self):
        root = Path(__file__).resolve().parents[1]
        spec = (root / "packaging" / "foursight-desktop.spec").read_text(encoding="utf-8")
        launcher = (root / "packaging" / "desktop_entry.py").read_text(encoding="utf-8")
        self.assertIn("packaging/desktop_entry.py", spec)
        self.assertIn("from foursight.desktop import main", launcher)
        self.assertIn("collect_data_files", spec)
        self.assertIn('collect_data_files("qtawesome")', spec)
        self.assertIn('"foursight/resources/data/demo_input.json"', spec)
        self.assertIn('"foursight/resources/data"', spec)
        self.assertIn('glob("*.jpg")', spec)
        self.assertIn('"foursight/resources/report"', spec)
        self.assertIn('"presentations/4Sight_팀_역할분담도.html"', spec)
        self.assertIn('"THIRD_PARTY_NOTICES.md"', spec)
        for license_file in (
            "SIL-OFL-1.1.txt",
            "Apache-2.0.txt",
            "CC-BY-4.0.txt",
            "LGPL-3.0.txt",
            "GPL-2.0.txt",
            "GPL-3.0.txt",
            "Python-2.0.txt",
            "NumPy-LICENSE.txt",
            "QtPy-LICENSE.txt",
            "PyInstaller-COPYING.txt",
            "CC-BY-3.0.txt",
            "CC-BY-SA-3.0.txt",
            "CC-BY-SA-2.0.txt",
        ):
            self.assertIn(license_file, spec)
        self.assertIn('str(ROOT / "LICENSE")', spec)
        self.assertIn("BUNDLE", spec)
        self.assertNotIn("web/index.html", spec)

    def test_team_role_map_has_process_swimlanes_without_personal_emphasis(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "presentations" / "4Sight_팀_역할분담도.html").read_text(encoding="utf-8")
        self.assertIn('class="process-map"', html)
        self.assertEqual(html.count('class="process-stage"'), 5)
        self.assertEqual(html.count('class="process-lane"'), 3)
        self.assertIn("검증 실패", html)
        self.assertIn("재작업", html)
        self.assertNotIn('class="person lead"', html)
        self.assertNotIn(".person.lead", html)
        self.assertNotIn(">LEAD<", html)
        self.assertIn("grid-template-columns: repeat(3, 1fr)", html)

    def test_team_role_map_shows_the_decision_support_flow(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "presentations" / "4Sight_팀_역할분담도.html").read_text(encoding="utf-8")
        self.assertIn('class="decision-flow"', html)
        self.assertEqual(html.count('class="decision-step'), 6)
        for stage in (
            "브리핑 요청 인식",
            "브리핑 데이터 조회",
            "근거 탐색 및 분석",
            "제약·누락 정보 검증",
            "4개 관점 의사결정 지원",
            "담당자 최종 승인",
        ):
            self.assertIn(stage, html)
        self.assertEqual(html.count('class="decision-step persona-step"'), 1)
        self.assertIn("고정된 4개 관점으로 동시에 분석", html)
        self.assertNotIn("가중치", html)
        self.assertNotIn("성향 설정", html)

    def test_team_role_map_uses_the_four_named_agent_personas(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "presentations" / "4Sight_팀_역할분담도.html").read_text(encoding="utf-8")
        self.assertEqual(html.count('class="persona-card"'), 4)
        for text in (
            "부스트", "도전자", "확장적 사고", "참여 확대 가능성",
            "버디", "현실주의자", "논리적 사고", "실행 가능성",
            "루미", "상상가", "창의적 사고", "참여 경험과 차별성",
            "세이프", "수호자", "예방적 사고", "운영 안정성",
        ):
            self.assertIn(text, html)
        for old_name in ("성과 추구형", "실속 중심형", "경험 창출형", "안정 운영형"):
            self.assertNotIn(old_name, html)

    def test_team_role_map_pdf_is_packaged_for_download(self):
        root = Path(__file__).resolve().parents[1]
        pdf = root / "presentations" / "4Sight_팀_역할분담도.pdf"
        self.assertTrue(pdf.exists())
        self.assertGreater(pdf.stat().st_size, 20_000)
        self.assertEqual(pdf.read_bytes()[:5], b"%PDF-")
        spec = (root / "packaging" / "foursight-desktop.spec").read_text(encoding="utf-8")
        self.assertIn('presentations/4Sight_팀_역할분담도.pdf', spec)

    def test_macos_bundle_version_matches_project_version(self):
        root = Path(__file__).resolve().parents[1]
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        spec = (root / "packaging" / "foursight-desktop.spec").read_text(encoding="utf-8")
        project_version = pyproject.split('version = "', 1)[1].split('"', 1)[0]
        bundle_version = spec.split('"CFBundleShortVersionString": "', 1)[1].split('"', 1)[0]
        self.assertEqual(bundle_version, project_version)

    def test_report_photo_assets_are_packaged_and_attributed(self):
        root = Path(__file__).resolve().parents[1]
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        notice = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for filename in ("andong-mask-festival.jpg", "jinju-lantern-festival.jpg", "seoul-lantern-festival.jpg"):
            self.assertTrue((root / "foursight" / "resources" / "report" / filename).is_file())
        self.assertIn('"resources/report/*.jpg"', pyproject)
        self.assertIn("Robert", notice)
        self.assertIn("Asfreeas", notice)
        self.assertIn("travel oriented", notice)
        self.assertIn("CC BY-SA 3.0", notice)


if __name__ == "__main__":
    unittest.main()
