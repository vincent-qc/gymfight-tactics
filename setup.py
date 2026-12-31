"""Keep the checkout's internal env imports private to the installed library."""
import re
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildRuntime(build_py):
    def find_package_modules(self, package, package_dir):
        modules = super().find_package_modules(package, package_dir)
        tools = {"import_research", "import_tables", "audit", "process"}
        return [
            entry for entry in modules
            if entry[1] not in tools
            and not entry[1].startswith("test_")
            and not entry[1].endswith("_test")
        ]

    def build_module(self, module, module_file, package):
        # Qualify imports in the build tree only. A generic top-level 'env'
        # package would collide with other projects on the user's sys.path.
        output, copied = super().build_module(module, module_file, package)
        if copied:
            path = Path(output)
            source = path.read_text(encoding="utf-8")
            source = re.sub(r"\bfrom env\.", "from gymfight_tactics.env.", source)
            source = source.replace("entry_point='env.", "entry_point='gymfight_tactics.env.")
            path.write_text(source, encoding="utf-8")
        return output, copied


setup(cmdclass={"build_py": BuildRuntime})
