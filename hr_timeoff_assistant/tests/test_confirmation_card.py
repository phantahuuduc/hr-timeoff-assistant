"""Kiểm thử thẻ xác nhận trên trình duyệt thật (HTA-67, HTA-83; REQ-FUNC-04, 05, 07; T-CHAT-06, T-CHAT-07).

Năm tour ở ``static/tests/tours/confirmation_card_tour.js``, chạy với câu trả lời máy chủ giả. Cần Chrome và gói
``websocket-client``; ảnh ``odoo:19.0`` không có nên trên CI các ca này tự bỏ qua, phải chạy ở máy có Chrome.
"""
from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install", "hta_card")
class TestConfirmationCard(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        new_test_user(cls.env, login="hta_card_nv", groups="base.group_user")

    def run_tour(self, name):
        self.start_tour("/odoo", name, login="hta_card_nv")

    def test_confirm(self):
        self.run_tour("hta_card_confirm")

    def test_cancel(self):
        self.run_tour("hta_card_cancel")

    def test_expired(self):
        self.run_tour("hta_card_expired")

    def test_restored_after_reload(self):
        self.run_tour("hta_card_restored")

    def test_withdraw(self):
        self.run_tour("hta_card_withdraw")
