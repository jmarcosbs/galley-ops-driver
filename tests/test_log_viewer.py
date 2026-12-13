import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from log_viewer import LogWindow, default_log_directory, read_log_tail


class LogTailTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'service.log'

    def test_missing_log_is_explained(self):
        self.assertIn('ainda não', read_log_tail(self.path))

    def test_utf8_and_malformed_bytes_are_displayed(self):
        self.path.write_bytes('📥 impressão\n'.encode() + b'bad\xff\n')
        text = read_log_tail(self.path)
        self.assertIn('📥 impressão', text)
        self.assertIn('bad\ufffd', text)

    def test_reads_only_latest_complete_lines_with_byte_and_line_limits(self):
        self.path.write_text('old\n' + ''.join(f'line {i}\n' for i in range(100)), encoding='utf-8')
        self.assertEqual(read_log_tail(self.path, max_bytes=200, max_lines=2), 'line 98\nline 99\n')

    def test_tail_handles_one_oversized_line(self):
        self.path.write_bytes(b'x' * 10000)
        self.assertLessEqual(len(read_log_tail(self.path, max_bytes=100)), 100)

    def test_rereads_after_truncation_or_rotation(self):
        self.path.write_text('before\n', encoding='utf-8')
        self.assertEqual(read_log_tail(self.path), 'before\n')
        self.path.rename(self.path.with_suffix('.old'))
        self.path.write_text('after\n', encoding='utf-8')
        self.assertEqual(read_log_tail(self.path), 'after\n')

    def test_permission_error_does_not_crash_viewer(self):
        with patch.object(Path, 'open', side_effect=PermissionError('denied')):
            self.assertIn('Não foi possível ler', read_log_tail(self.path))

    def test_packaged_config_uses_installation_logs_outside_executable_folder(self):
        with patch('log_viewer.sys.frozen', True, create=True), patch('log_viewer.sys.executable', '/install/GalleyPrinterConfig/GalleyPrinterConfig.exe'):
            self.assertEqual(default_log_directory(), Path('/install/logs'))


class LogWindowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.viewer = LogWindow.__new__(LogWindow)
        self.viewer.window = Mock()
        self.viewer.timer = 'scheduled-refresh'
        self.viewer.follow = Mock()

    def test_closing_cancels_refresh_before_destroying(self):
        self.viewer.close()
        self.viewer.window.after_cancel.assert_called_once_with('scheduled-refresh')
        self.viewer.window.destroy.assert_called_once()
        self.assertIsNone(self.viewer.timer)

    def test_parent_destroy_cancels_scheduled_callback(self):
        self.viewer.on_destroy(Mock(widget=self.viewer.window))
        self.viewer.window.after_cancel.assert_called_once_with('scheduled-refresh')
        self.assertIsNone(self.viewer.timer)

    def test_destroying_child_does_not_stop_refresh(self):
        self.viewer.on_destroy(Mock(widget=Mock()))
        self.viewer.window.after_cancel.assert_not_called()

    def test_paused_viewer_does_not_read_but_keeps_polling(self):
        self.viewer.follow.get.return_value = False
        self.viewer.refresh = Mock()
        self.viewer.tick()
        self.viewer.refresh.assert_not_called()
        self.viewer.window.after.assert_called_once_with(1000, self.viewer.tick)

    def test_live_viewer_refreshes_and_reschedules(self):
        self.viewer.follow.get.return_value = True
        self.viewer.refresh = Mock()
        self.viewer.tick()
        self.viewer.refresh.assert_called_once()
        self.viewer.window.after.assert_called_once_with(1000, self.viewer.tick)


if __name__ == '__main__':
    unittest.main()
