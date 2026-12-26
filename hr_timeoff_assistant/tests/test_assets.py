"""HTA-11: tài nguyên của widget nằm trong web.assets_backend và biên dịch được (HTA-11, REQ-CHAT-01, SDS 3.1).

Ảnh odoo:19.0 không có trình duyệt nên CI không chạy được test giao diện. Test này kiểm phần
CI kiểm được: Odoo thật sự gom tệp của widget vào bộ tài nguyên backend, biên dịch SCSS không lỗi
và đưa component, template vào bộ JS. Một lỗi SCSS không làm cài module thất bại, nhưng làm hỏng
toàn bộ CSS của backend cho mọi người dùng — nên phải chặn ở đây.

Hành vi trên trình duyệt (mở panel, gửi câu, hiện lỗi tiếng Việt) kiểm bằng tay theo kịch bản T-CHAT-03.
"""
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "hta_assets")
class TestAssistantAssets(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bundle = cls.env["ir.qweb"]._get_asset_bundle("web.assets_backend")

    def test_files_are_in_backend_bundle(self):
        urls = [asset.url for asset in self.bundle.stylesheets + self.bundle.javascripts + self.bundle.templates]
        for path in (
            "/hr_timeoff_assistant/static/src/scss/assistant.scss",
            "/hr_timeoff_assistant/static/src/js/assistant_systray.js",
            "/hr_timeoff_assistant/static/src/js/chat_panel.js",
            "/hr_timeoff_assistant/static/src/js/message_list.js",
            "/hr_timeoff_assistant/static/src/js/message_links.js",
            "/hr_timeoff_assistant/static/src/js/citation_block.js",
            "/hr_timeoff_assistant/static/src/js/confirmation_card.js",
            "/hr_timeoff_assistant/static/src/xml/assistant_templates.xml",
        ):
            with self.subTest(path=path):
                self.assertIn(path, urls)

    def test_scss_compiles_without_error(self):
        css = b"".join(self.bundle.css().mapped("raw")).decode()
        self.assertEqual(self.bundle.css_errors, [])
        # Odoo không ném lỗi khi SCSS hỏng mà chèn khối này vào CSS (assetsbundle.py, css()).
        self.assertNotIn("CSS error message", css)
        self.assertIn(".o_hta_panel", css)

    def test_js_bundle_registers_widget(self):
        js = b"".join(self.bundle.js().mapped("raw")).decode()
        # Khóa registry systray và tên template đều phải có trong bộ JS đã gom.
        self.assertIn("hr_timeoff_assistant.AssistantSystray", js)
        self.assertIn("hr_timeoff_assistant.ChatPanel", js)
        # chat_panel.js ghép đường dẫn từ hằng ROUTE ("…/chat") với "/send", "/history",
        # nên chỉ phần gốc xuất hiện nguyên văn trong bộ JS.
        self.assertIn('"/hr_timeoff_assistant/chat"', js)
