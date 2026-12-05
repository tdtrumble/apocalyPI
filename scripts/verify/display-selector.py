#!/usr/bin/env python3
"""GUI keep/revert checks with xrandr mocked; never changes the host display."""
import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader('display', str(ROOT / 'image/overlay/usr/local/bin/apocalypi-display'))
spec = importlib.util.spec_from_loader(loader.name, loader)
display = importlib.util.module_from_spec(spec)
loader.exec_module(display)


class SelectorTests(unittest.TestCase):
    def check_choice(self, keep):
        info = dict(output='HDMI-1', current='800x600', best='1024x768',
                    modes=['1920x1080', '1280x720', '1024x768', '800x600'], monitor='test-monitor')
        real_tk = tk.Tk
        def make_root():
            root = real_tk()
            def click(label):
                if label == 'Apply':
                    listing = next(child for child in root.winfo_children() if child.winfo_class() == 'Listbox')
                    self.assertNotIn('1920x1080', listing.get(0, 'end'))
                    self.assertNotIn('1280x720', listing.get(0, 'end'))
                def visit(widget):
                    for child in widget.winfo_children():
                        if child.winfo_class() == 'TButton' and child.cget('text') == label:
                            child.invoke(); return True
                        if visit(child): return True
                    return False
                self.assertTrue(visit(root), label)
            root.after(300, lambda: click('Apply'))
            root.after(700, lambda: click('Keep this resolution' if keep else 'Cancel / revert'))
            return root
        with tempfile.TemporaryDirectory() as directory, patch.object(tk, 'Tk', make_root), patch.object(display, 'apply') as apply:
            path = Path(directory) / 'display.json'
            display.selector(info, path, {})
            self.assertEqual([call.args[1] for call in apply.call_args_list],
                             ['1024x768'] if keep else ['1024x768', '800x600'])
            self.assertEqual(path.exists(), keep)

    def test_keep_remembers_monitor(self): self.check_choice(True)
    def test_revert_restores_previous_mode(self): self.check_choice(False)

    def test_apply_rejects_large_modes_even_if_advertised(self):
        info = dict(output='HDMI-1', modes=['1920x1080', '1280x720', '1024x768'])
        with patch.object(display.subprocess, 'run') as run:
            for mode in ('1920x1080', '1280x720', '1024x800', '1280x480'):
                with self.assertRaises(ValueError): display.apply(info, mode)
            run.assert_not_called()

    def test_unsafe_saved_mode_becomes_automatic(self):
        info = dict(output='HDMI-1', modes=['1024x768', '800x600'], current='1024x768',
                    best='1024x768', preferred=None, monitor='test-monitor')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'display.json'
            with patch.object(display.subprocess, 'check_output', return_value=''), \
                 patch.object(display, 'parse_display', return_value=info), \
                 patch.object(display, 'preferences', return_value=(path, {'test-monitor': '1920x1080'})), \
                 patch.object(display, 'apply') as apply, \
                 patch('sys.argv', ['apocalypi-display', '--startup']):
                display.main()
            import json
            self.assertEqual(json.loads(path.read_text())['test-monitor'], 'auto')
            apply.assert_not_called()


if __name__ == '__main__': unittest.main(verbosity=2)
