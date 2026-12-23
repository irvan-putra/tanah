"""Every module of the model is loaded, so none of them is dead by accident."""

import importlib
import pkgutil
import unittest

import tanah


class Package(unittest.TestCase):
    def test_every_module_loads(self) -> None:
        modules = sorted(module.name for module in pkgutil.iter_modules(tanah.__path__))
        self.assertIn("tanah.model", ["tanah." + name for name in modules])
        for name in modules:
            imported = importlib.import_module("tanah." + name)
            self.assertEqual(imported.__name__, "tanah." + name)
