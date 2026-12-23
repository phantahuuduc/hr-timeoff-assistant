from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'hta_install')
class TestInstall(TransactionCase):
    """Khung module đã cài được (REQ-CORE-01)."""

    def test_module_installed(self):
        module = self.env['ir.module.module'].search(
            [('name', '=', 'hr_timeoff_assistant')])
        self.assertEqual(len(module), 1, "Không tìm thấy module hr_timeoff_assistant")
        self.assertEqual(module.state, 'installed')
        self.assertEqual(module.latest_version, '19.0.1.0.0')
