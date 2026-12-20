"""HTA-06: trường assistant_origin trên hr.leave (và min_notice_days trên hr.leave.type)."""
from lxml import etree
from odoo.tests import tagged

from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_leave")
class TestHrLeaveExtension(AssistantCase):

    def test_leave_created_by_hand_is_not_assistant(self):
        leave = self._new_leave(self.employee_a)
        self.assertFalse(leave.assistant_origin)
        self.assertFalse(leave.assistant_conversation_id)

    def test_leave_created_by_assistant_is_marked(self):
        conversation = self._new_conversation(self.user_a)
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": "2027-03-02",
            "request_date_to": "2027-03-02",
            "assistant_origin": True,
            "assistant_conversation_id": conversation.id,
        })
        self.assertTrue(leave.assistant_origin)
        self.assertEqual(leave.assistant_conversation_id, conversation)
        self.assertEqual(leave.state, "confirm", "Đơn của trợ lý vẫn theo luồng duyệt bình thường")

    def test_fields_are_readonly_and_not_copied(self):
        for name in ("assistant_origin", "assistant_conversation_id"):
            field = self.env["hr.leave"]._fields[name]
            self.assertTrue(field.readonly, f"{name} phải readonly")
            self.assertFalse(field.copy, f"{name} không được sao chép khi nhân bản đơn")

    def test_core_methods_not_overridden(self):
        """DEC-11: module chỉ thêm trường, không ghi đè luồng của hr_holidays."""
        Leave = type(self.env["hr.leave"])
        for method in ("create", "write", "action_approve", "_action_validate", "action_refuse"):
            for klass in Leave.__mro__:
                if method in vars(klass):
                    self.assertNotIn(
                        "hr_timeoff_assistant", klass.__module__,
                        f"Module không được ghi đè hr.leave.{method}")

    def test_form_view_shows_readonly_field(self):
        arch = self.env["hr.leave"].get_view(
            self.env.ref("hr_holidays.hr_leave_view_form").id, "form")["arch"]
        node = etree.fromstring(arch).xpath("//field[@name='assistant_origin']")
        self.assertTrue(node, "Form đơn nghỉ chưa có trường assistant_origin")
        self.assertIn(node[0].get("readonly"), ("1", "True", "true"))

    def test_leave_type_min_notice_days(self):
        self.assertEqual(self.leave_type.min_notice_days, 0)
        self.leave_type.min_notice_days = 3
        self.assertEqual(self.leave_type.min_notice_days, 3)
        arch = self.env["hr.leave.type"].get_view(
            self.env.ref("hr_holidays.edit_holiday_status_form").id, "form")["arch"]
        self.assertIn('name="min_notice_days"', arch)
