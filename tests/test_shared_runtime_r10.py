"""Standalone ZIPs must find the existing development runtime before calling pip."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import shared_runtime as shared


class Discovery(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base=Path(d.name).resolve()
        env=patch.dict(os.environ,LOCALAPPDATA=str(self.base/"user"),
                       PANDORA_SHARED_RUNTIME="",PANDORA_DEV_PYTHON="")
        env.start()
        self.addCleanup(env.stop)
        self.central=self.base/"PandoraApp"/"Shared_Runtime"
        self.standalone=self.base/"R10"

    def installed(self,folder):
        target=folder/"Environments"/"trinity311_example"
        (target/"Scripts").mkdir(parents=True)
        (target/"Scripts/python.exe").touch()
        (target/"ready").touch()

    def test_zip_beside_pandoraapp_prefers_existing_runtime(self):
        self.installed(self.central)
        self.installed(self.base/"Shared_Runtime")
        self.assertEqual(shared.resolve_shared(self.standalone),self.central)
        for group in ("Trinity","Trinty"):
            self.assertEqual(shared.resolve_shared(self.base/"PandoraApp"/group/"R9"),self.central)

    def test_installer_remembers_runtime_across_extractions(self):
        self.installed(self.central)
        shared.remember_shared(self.central)
        moved=self.base/"elsewhere"/"R11"
        self.assertEqual(shared.resolve_shared(moved),self.central)
        with patch.dict(os.environ,PANDORA_SHARED_RUNTIME=str(self.base/"explicit")):
            self.assertEqual(shared.resolve_shared(moved),self.base/"explicit")
            shared.remember_shared(self.base/"explicit")
        self.assertEqual(shared.resolve_shared(moved),self.central)

    def test_invalid_or_removed_location_is_ignored(self):
        self.installed(self.central)
        shared.remember_shared(self.base/"missing")
        self.assertEqual(shared.resolve_shared(self.standalone),self.central)
        shared.user_locator().write_text("{")
        self.assertEqual(shared.resolve_shared(self.standalone),self.central)

    def test_offline_mode_cannot_install(self):
        with patch.object(shared,"ROOT",self.standalone), patch.object(shared,"SHARED",self.central), \
             patch.object(shared,"ENV",self.central/"Environments"), patch.object(shared,"share_models"), \
             patch.object(shared.sys,"argv",["shared_runtime.py","--offline","--check"]), \
             patch("builtins.print"), patch.object(shared.subprocess,"run") as subprocess_run:
            self.assertEqual(shared.prepare(),1)
            subprocess_run.assert_not_called()
            self.assertFalse(shared.user_locator().exists())

