import unittest
from pathlib import Path

from foursight.paths import get_data_dir


class CrossPlatformPathTest(unittest.TestCase):
    def test_windows_uses_appdata(self):
        path = get_data_dir(system="Windows", home=Path("C:/Users/demo"), environ={"APPDATA": "C:/Users/demo/AppData/Roaming"})
        self.assertEqual(path.as_posix(), "C:/Users/demo/AppData/Roaming/4Sight")

    def test_macos_uses_application_support(self):
        path = get_data_dir(system="Darwin", home=Path("/Users/demo"), environ={})
        self.assertEqual(path, Path("/Users/demo/Library/Application Support/4Sight"))

    def test_linux_uses_xdg_data_home(self):
        path = get_data_dir(system="Linux", home=Path("/home/demo"), environ={"XDG_DATA_HOME": "/var/demo-data"})
        self.assertEqual(path, Path("/var/demo-data/4Sight"))

    def test_environment_override_has_priority(self):
        path = get_data_dir(system="Windows", home=Path("C:/Users/demo"), environ={"FOURSIGHT_DATA_DIR": "/shared/foursight"})
        self.assertEqual(path, Path("/shared/foursight"))


if __name__ == "__main__":
    unittest.main()
