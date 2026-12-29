/**
 * Tour kiểm thử thẻ xác nhận trên trình duyệt (HTA-67, HTA-83, T-CHAT-06, T-CHAT-07; SDS 6.2, 6.3, 7.4).
 *
 * Máy chủ được thay bằng câu trả lời giả đúng khuôn SDS 7.4, nên tour không cần khóa AI và không chờ HTA-24,
 * HTA-25. Phần máy chủ tạo đơn thật do T-FUNC-04 đến T-FUNC-06 kiểm. Chạy từ ``tests/test_confirmation_card.py``.
 */
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";

const CARD = ".o_hta_card";
const INPUT = ".o_hta_textarea";
const ok = (data) => ({ status: "ok", data });
const fail = (code, message) => ({ status: "error", error: { code, message } });

const CREATE = {
    kind: "create_leave",
    draft_id: 17,
    summary: {
        leave_type: "Phép năm", date_from: "2026-12-28", date_to: "2026-12-29", number_of_days: 1.5,
        balance_before: 1, balance_after: -0.5, balance_unit: "day", reason: "Việc <b>gia đình</b>",
    },
    warnings: [{ code: "TEAM_OVERLAP", text: "Có 1 đồng nghiệp cùng phòng nghỉ ngày 29/12." }],
};
const WITHDRAW = {
    kind: "withdraw_leave",
    leave_id: 41,
    summary: { leave_type: "Phép năm", date_from: "2026-12-28", date_to: "2026-12-28", number_of_days: 1 },
};

let calls = [];

function check(condition, message) {
    if (!condition) {
        throw new Error(message);
    }
}

function checkCalls(...expected) {
    check(JSON.stringify(calls) === JSON.stringify(expected), `Gọi máy chủ sai: ${JSON.stringify(calls)}`);
}

const NO_HISTORY = { conversation_id: null, messages: [], pending_action: null };

/** ``replies``: endpoint → các câu trả lời theo thứ tự gọi. */
function fakeServer(pendingAction, replies, history = NO_HISTORY) {
    calls = [];
    const original = rpc._rpc;
    let messageId = 100;
    const send = () => ok({
        conversation_id: 1, message_id: ++messageId, answer: "Anh/chị xem lại giúp.", citations: [], pending_action: pendingAction,
    });
    rpc._rpc = (url, params, settings) => {
        const [, name] = url.match(/^\/hr_timeoff_assistant\/(?:chat|config)\/(\w+)$/) || [];
        if (!name) {
            return original(url, params, settings);
        }
        if (name === "public") {
            return Promise.resolve(ok({ assistant_enabled: true, provider_configured: true, rate_limit_per_hour: 60 }));
        }
        if (name === "history") {
            return Promise.resolve(ok(history));
        }
        if (name === "send") {
            return Promise.resolve(send());
        }
        calls.push([name, params]);
        return Promise.resolve(replies[name].shift());
    };
}

const openCard = (pendingAction, replies) => [
    {
        content: "Mở trợ lý",
        trigger: ".o_hta_systray_toggle",
        run(helpers) {
            fakeServer(pendingAction, replies);
            return helpers.click();
        },
    },
    { trigger: `${INPUT}:enabled`, run: "edit Tạo đơn nghỉ" },
    { trigger: ".o_hta_send:enabled", run: "click" },
    {
        content: "Có thẻ thì khóa ô nhập, không nút nào được chọn sẵn, chưa gọi máy chủ",
        trigger: `.o_hta_panel:has(${CARD}):has(${INPUT}:disabled)`,
        run() {
            check(!document.activeElement.closest(CARD), "Có nút trên thẻ đang được chọn sẵn");
            const buttons = [...document.querySelectorAll(`${CARD} button`)].map((b) => b.className);
            check(buttons[0].includes("cancel") && buttons[1].includes("confirm"), "Nút Hủy phải ở bên trái");
            checkCalls();
        },
    },
];

const closed = `.o_hta_panel:not(:has(${CARD})):has(${INPUT}:enabled)`;
const tour = (name, steps) => registry.category("web_tour.tours").add(name, { steps: () => steps });

tour("hta_card_confirm", [
    ...openCard(CREATE, {
        confirm: [
            fail("LEAVE_VALIDATION_FAILED", "Số ngày nghỉ vượt số dư."),
            ok({ leave_id: 9, leave_name: "Phép năm", url: "/odoo/my-time-off/9", state: "confirm" }),
        ],
    }),
    {
        content: "Thẻ đủ thông tin, chữ của người dùng không thành HTML",
        trigger: CARD,
        run() {
            const text = this.anchor.textContent;
            for (const part of ["Phép năm", "28/12/2026", "29/12/2026", "1,5 ngày làm việc", "Việc <b>gia đình</b>",
                "1 ngày", "-0,5 ngày", "Có 1 đồng nghiệp cùng phòng nghỉ ngày 29/12."]) {
                check(text.includes(part), `Thẻ thiếu: ${part}`);
            }
        },
    },
    { trigger: `${CARD} .o_hta_card_confirm:contains(Xác nhận gửi)`, run: "click" },
    { content: "Odoo từ chối thì giữ thẻ", trigger: `.o_hta_bubble_error:contains(vượt số dư)` },
    { trigger: `${CARD} .o_hta_card_confirm:enabled`, run: "click" },
    { trigger: `${closed} .o_hta_bubble_assistant:contains(đang chờ duyệt)` },
    {
        trigger: '.o_hta_body a[href="/odoo/my-time-off/9"]:contains(Mở đơn)',
        run: () => checkCalls(["confirm", { draft_id: 17 }], ["confirm", { draft_id: 17 }]),
    },
]);

tour("hta_card_cancel", [
    ...openCard(CREATE, { cancel: [ok({ draft_id: 17, state: "cancelled" })] }),
    { trigger: `${CARD} .o_hta_card_cancel:contains(Hủy)`, run: "click" },
    {
        trigger: `${closed} .o_hta_bubble_assistant:contains(chưa có đơn nào được gửi)`,
        run: () => checkCalls(["cancel", { draft_id: 17 }]),
    },
]);

tour("hta_card_expired", [
    ...openCard(CREATE, { confirm: [fail("DRAFT_EXPIRED", "Đơn này đã quá 15 phút. Anh/chị nhắn lại giúp.")] }),
    { trigger: `${CARD} .o_hta_card_confirm`, run: "click" },
    { trigger: `${closed} .o_hta_bubble_error:contains(quá 15 phút)` },
]);

tour("hta_card_restored", [
    {
        content: "Mở trợ lý sau khi tải lại trang, máy chủ báo còn bản nháp chờ",
        trigger: ".o_hta_systray_toggle",
        run(helpers) {
            fakeServer(null, { confirm: [ok({ leave_id: 9, url: "/odoo/time-off/9", state: "confirm" })] }, {
                conversation_id: 1,
                messages: [{ id: 5, role: "assistant", body: "Anh/chị xem lại giúp.", citations: [] }],
                pending_action: CREATE,
            });
            return helpers.click();
        },
    },
    {
        content: "Thẻ hiện lại cùng câu trả lời cũ, ô nhập khóa, chưa gọi máy chủ",
        trigger: `.o_hta_panel:has(.o_hta_bubble_assistant:contains(xem lại giúp)):has(${INPUT}:disabled) ${CARD}`,
        run() {
            check(this.anchor.textContent.includes("28/12/2026"), "Thẻ thiếu ngày");
            checkCalls();
        },
    },
    { trigger: `${CARD} .o_hta_card_confirm:enabled`, run: "click" },
    {
        trigger: `${closed} .o_hta_bubble_assistant:contains(đang chờ duyệt)`,
        run: () => checkCalls(["confirm", { draft_id: 17 }]),
    },
]);

tour("hta_card_withdraw", [
    ...openCard(WITHDRAW, { withdraw: [ok({ leave_id: 41, withdrawn: true })] }),
    { content: "Giữ đơn thì không gọi máy chủ", trigger: `${CARD} .o_hta_card_cancel:contains(Giữ đơn)`, run: "click" },
    { trigger: `${closed} .o_hta_bubble_assistant:contains(giữ nguyên)`, run: () => checkCalls() },
    { trigger: `${INPUT}:enabled`, run: "edit Rút đơn" },
    { trigger: ".o_hta_send:enabled", run: "click" },
    {
        trigger: `${CARD}:not(:has(.o_hta_card_balances)) .o_hta_card_confirm:contains(Xác nhận rút)`,
        run: "click",
    },
    {
        trigger: `${closed} .o_hta_bubble_assistant:contains(Đã rút đơn nghỉ)`,
        run: () => checkCalls(["withdraw", { leave_id: 41 }]),
    },
]);
