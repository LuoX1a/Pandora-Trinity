"""Structural UI contract checks: no Qt runtime needed."""
import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SRC=(ROOT/'pandora_legacy_v4_1_1.py').read_text(encoding='utf-8')
TREE=ast.parse(SRC)


def find_method(name):
    for node in ast.walk(TREE):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name==name:
            yield node


class TrinityUiRegressionTests(unittest.TestCase):
    def test_backend_refresh_does_not_force_xverse(self):
        fns=list(find_method('on_mouth_backend_changed'))
        self.assertEqual(len(fns),1)
        for node in ast.walk(fns[0]):
            if isinstance(node,ast.Assign):
                for target in node.targets:
                    if isinstance(target,ast.Attribute) and target.attr=='active_mouth_backend_name':
                        self.fail('UI refresh must never change facial engine to XVERSE')

    def test_trinity_status_exposes_real_worker_message(self):
        self.assertIn('eye.ritnet_status',SRC)
        self.assertIn('setToolTip(status[:2000])',SRC)

    def test_performance_source_uses_current_backend(self):
        text=(ROOT/'pandora/ui/resource_monitor.py').read_text(encoding='utf-8')
        self.assertIn('mouth_engine_name',text)
        self.assertNotIn('f"XVERSE ONNX ',text)

    def test_distinguishable_build(self):
        label='Pandora Trinity · 1.5.4e · R15 RC1'
        self.assertGreaterEqual(SRC.count(label),3)
        self.assertIn('self.setWindowTitle("'+label+'")',SRC)

if __name__=='__main__':unittest.main()
