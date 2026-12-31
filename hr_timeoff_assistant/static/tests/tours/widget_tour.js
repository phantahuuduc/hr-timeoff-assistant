/**
 * Tour kiểm thử widget trên trình duyệt (HTA-69, T-CHAT-03; REQ-CHAT-01, REQ-CHAT-03, REQ-CHAT-05, REQ-CORE-02).
 *
 * Khác ``confirmation_card_tour.js``: ở đây gọi máy chủ thật, chỉ mô hình AI là bản giả. Chạy từ ``tests/test_widget.py``.
 */
import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

const PANEL = ".o_hta_panel";
const INPUT = `${PANEL} .o_hta_textarea`;
const SEND = `${PANEL} .o_hta_send`;
const QUESTION = "Tôi còn bao nhiêu ngày phép?";
const HISTORY = `${PANEL}:has(.o_hta_bubble_user:contains(${QUESTION})):has(.o_hta_bubble_assistant:contains(câu trả lời thử))`;

const open = { content: "Mở trợ lý từ systray", trigger: ".o_hta_systray_toggle", run: "click" };
const tour = (name, steps) => registry.category("web_tour.tours").add(name, { steps: () => steps });

function check(condition, message) {
    if (!condition) {
        throw new Error(message);
    }
}

tour("hta_widget_chat", [
    { trigger: `body:not(:has(${PANEL}))` },
    open,
    { content: "Bấm gợi ý chỉ điền sẵn, chưa gửi", trigger: `${PANEL} .o_hta_chip:contains(${QUESTION})`, run: "click" },
    {
        trigger: `${SEND}:enabled`,
        run(helpers) {
            check(document.querySelector(INPUT).value === QUESTION, "Gợi ý chưa được điền vào ô nhập");
            check(!document.querySelector(`${PANEL} .o_hta_bubble_user`), "Bấm gợi ý không được tự gửi");
            return helpers.click();
        },
    },
    { content: "Có câu trả lời, ô nhập trống và mở lại", trigger: HISTORY },
    { trigger: `${INPUT}:enabled`, run: () => check(!document.querySelector(INPUT).value, "Gửi xong ô nhập còn chữ cũ") },
    { trigger: `${PANEL} button[title='Thu nhỏ']`, run: "click" },
    { trigger: `.o_hta_systray:has(.d-none ${PANEL})` },
    open,
    { content: "Mở lại vẫn thấy hội thoại", trigger: HISTORY },
    { trigger: `${PANEL} button[title='Thu nhỏ']`, run: "click" },
    stepUtils.showAppsMenuItem(),
    { trigger: '.o_app[data-menu-xmlid="hr_holidays.menu_hr_holidays_root"]', run: "click" },
    { content: "Đã sang màn hình Time Off", trigger: ".o_menu_brand:contains(Time Off)" },
    open,
    { content: "Đổi menu vẫn giữ phiên", trigger: HISTORY },
]);

tour("hta_widget_reload", [
    open,
    { content: "Tải lại trang vẫn thấy hội thoại, lấy từ máy chủ", trigger: HISTORY },
]);

const PASTED = "Đơn của tôi được duyệt chưa?";

tour("hta_widget_paste_enter", [
    open,
    {
        content: "Dán câu rồi Enter ngay, trang chưa kịp vẽ lại",
        trigger: `${INPUT}:enabled`,
        run() {
            const input = document.querySelector(INPUT);
            input.value = PASTED;
            input.dispatchEvent(new Event("input", { bubbles: true }));
            input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
        },
    },
    { trigger: `${PANEL}:has(.o_hta_bubble_user:contains(${PASTED})) .o_hta_textarea:enabled` },
    { trigger: INPUT, run: () => check(!document.querySelector(INPUT).value, "Gửi xong ô nhập còn chữ cũ") },
]);

const locked = (text) => [
    open,
    { trigger: `${PANEL} .o_hta_banner:contains(${text})` },
    { content: "Khóa ô nhập", trigger: `${PANEL}:has(.o_hta_textarea:disabled):has(.o_hta_send:disabled)` },
];
tour("hta_widget_disabled", locked("Trợ lý đang tạm tắt"));
tour("hta_widget_not_configured", locked("Trợ lý chưa được cấu hình"));
