/**
 * Thẻ xác nhận tạo đơn hoặc rút đơn. Người dùng bấm ở đây thì máy chủ mới ghi (BR-02).
 *
 * Truy vết: HTA-67 → REQ-FUNC-04, REQ-FUNC-05, REQ-FUNC-07 → SDS 6.1–6.3, 7.4 → T-CHAT-06.
 *
 * Thẻ chỉ vẽ ``pending_action`` và báo lại nút nào được bấm; gọi máy chủ là việc của ``chat_panel.js``.
 * Không tự đặt con trỏ vào nút nào: Enter vừa dùng để gửi câu hỏi không được thành Enter xác nhận.
 */
import { Component } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";

export class ConfirmationCard extends Component {
    static template = "hr_timeoff_assistant.ConfirmationCard";
    static props = { action: Object, isBusy: Boolean, onConfirm: Function, onCancel: Function };

    get labels() {
        return this.props.action.kind === "withdraw_leave"
            ? { title: _t("Xác nhận rút đơn nghỉ phép"), cancel: _t("Giữ đơn"), confirm: _t("Xác nhận rút") }
            : { title: _t("Xác nhận tạo đơn nghỉ phép"), cancel: _t("Hủy"), confirm: _t("Xác nhận gửi") };
    }

    get rows() {
        const s = this.props.action.summary || {};
        const rows = [
            [_t("Loại phép"), s.leave_type],
            [_t("Từ ngày"), formatDate(s.date_from)],
            [_t("Đến ngày"), formatDate(s.date_to)],
            [_t("Số ngày"), isNumber(s.number_of_days) && `${formatNumber(s.number_of_days)} ngày làm việc`],
            [_t("Lý do"), s.reason],
        ];
        return rows.filter(([, value]) => value).map(([label, value]) => ({ label, value }));
    }

    /** Rỗng khi loại phép không cần cấp phép: máy chủ trả số dư null (SDS 7.4). */
    get balances() {
        const s = this.props.action.summary || {};
        if (!isNumber(s.balance_before) || !isNumber(s.balance_after)) {
            return [];
        }
        const unit = s.balance_unit === "hour" ? "giờ" : "ngày";
        return [
            { label: _t("Số dư hiện tại"), value: `${formatNumber(s.balance_before)} ${unit}` },
            {
                label: _t("Còn lại sau đơn"),
                value: `${formatNumber(s.balance_after)} ${unit}`,
                isNegative: s.balance_after < 0,
            },
        ];
    }

    get warnings() {
        return this.props.action.warnings || [];
    }
}

const isNumber = (value) => typeof value === "number";
const formatNumber = (value) => String(value).replace(".", ",");
/** Đảo chuỗi thay vì qua ``Date``: đổi múi giờ có thể lùi mất một ngày. */
const formatDate = (iso) => (iso || "").split("-").reverse().join("/");
