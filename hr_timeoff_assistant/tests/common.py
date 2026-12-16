"""Dữ liệu dùng chung cho test của module (SDS 11.1)."""
from odoo.tests import TransactionCase, new_test_user


class AssistantCase(TransactionCase):
    """Hai nhân viên A, B, một cán bộ nhân sự và một loại nghỉ không cần cấp phép."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_a = new_test_user(cls.env, login="hta_user_a", groups="base.group_user")
        cls.user_b = new_test_user(cls.env, login="hta_user_b", groups="base.group_user")
        cls.user_hr = new_test_user(
            cls.env, login="hta_hr_officer",
            groups="base.group_user,hr_holidays.group_hr_holidays_user")
        Employee = cls.env["hr.employee"]
        cls.employee_a = Employee.create({"name": "Nhân viên A", "user_id": cls.user_a.id})
        cls.employee_b = Employee.create({"name": "Nhân viên B", "user_id": cls.user_b.id})
        cls.leave_type = cls.env["hr.leave.type"].create({
            "name": "Nghỉ thử nghiệm HTA",
            "requires_allocation": False,
            "request_unit": "day",
        })
        cls.Conversation = cls.env["hr.timeoff.assistant.conversation"]
        cls.Message = cls.env["hr.timeoff.assistant.message"]
        cls.Draft = cls.env["hr.timeoff.assistant.draft"]
        cls.Log = cls.env["hr.timeoff.assistant.log"]

    # Dữ liệu mẫu tạo bằng env của test (quyền hệ thống). Việc kiểm tra quyền người dùng
    # nằm ở test_security.py (HTA-05), nơi gọi with_user() trên từng thao tác.
    @classmethod
    def _new_conversation(cls, user, text="Tôi còn bao nhiêu ngày phép năm?"):
        conversation = cls.Conversation.create({"user_id": user.id})
        cls.Message.create({
            "conversation_id": conversation.id, "role": "user", "content": text})
        return conversation

    @classmethod
    def _new_draft(cls, user, employee, conversation=None):
        return cls.Draft.create({
            "user_id": user.id,
            "employee_id": employee.id,
            "conversation_id": conversation.id if conversation else False,
            "holiday_status_id": cls.leave_type.id,
            "date_from": "2027-03-01 01:00:00",
            "date_to": "2027-03-01 10:00:00",
            "number_of_days": 1,
            "reason": "Việc gia đình",
        })

    def _new_leave(self, employee, day="2027-03-01"):
        return self.env["hr.leave"].create({
            "employee_id": employee.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": day,
            "request_date_to": day,
        })
