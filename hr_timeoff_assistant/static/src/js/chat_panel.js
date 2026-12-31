/**
 * Panel hội thoại: gửi câu hỏi, nhận trả lời, khôi phục phiên trong ngày.
 *
 * Truy vết: HTA-11 → REQ-CHAT-02, REQ-CHAT-03, REQ-CHAT-05, REQ-CHAT-07 → SDS 6.1–6.3, 7.4 → T-CHAT-01, T-CHAT-02, T-CHAT-03.
 *
 * Chỉ nói chuyện với hai endpoint của HTA-10: ``chat/send`` và ``chat/history``. Mọi phản hồi
 * theo khuôn SDS 7.2: ``{status: "ok", data}`` hoặc ``{status: "error", error: {code, message}}``.
 * Câu lỗi tiếng Việt do máy chủ soạn (``error.message``), giao diện chỉ hiện ra, không tự dịch mã.
 *
 * HTA-07: trợ lý đang tắt, chưa cấu hình hoặc hết lượt hỏi thì khóa ô nhập (REQ-CORE-02, REQ-CORE-05).
 *
 * HTA-67: có ``pendingAction`` thì hiện thẻ xác nhận và khóa ô nhập (SDS 6.2). Nhờ vậy mỗi lúc chỉ có một thẻ:
 * muốn đổi ngày thì phải hủy thẻ cũ trước, không gửi nhầm hai đơn.
 */
import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { ConnectionLostError, rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";
import { MessageList } from "./message_list";
import { splitLinks } from "./message_links";

const ROUTE = "/hr_timeoff_assistant/chat";
const CONFIG_ROUTE = "/hr_timeoff_assistant/config/public";
// Khớp MAX_MESSAGE_CHARS của chat_controller.py (SDS 7.3). Máy chủ vẫn kiểm lại.
export const MAX_MESSAGE_CHARS = 2000;

// Loại thẻ → endpoint ghi dữ liệu và định danh gửi kèm (SDS 7.4).
const CARDS = {
    create_leave: { route: "confirm", idKey: "draft_id" },
    withdraw_leave: { route: "withdraw", idKey: "leave_id" },
};
// Gặp các mã này thì bấm lại cũng vô ích, nên gỡ thẻ. Lỗi khác giữ thẻ để thử lại hoặc hủy.
const FINAL_ERRORS = ["DRAFT_EXPIRED", "DRAFT_ALREADY_PROCESSED", "LEAVE_NOT_WITHDRAWABLE", "FORBIDDEN"];

// Loại thẻ lạ thì bỏ qua: khóa ô nhập mà không có nút bấm là người dùng bị kẹt.
const knownCard = (action) => (CARDS[action?.kind] ? action : null);

export class ChatPanel extends Component {
    static template = "hr_timeoff_assistant.ChatPanel";
    static components = { MessageList };
    static props = { onClose: Function };

    setup() {
        this.maxChars = MAX_MESSAGE_CHARS;
        // REQ-CHAT-05: bấm gợi ý chỉ điền sẵn vào ô nhập, không gửi ngay.
        this.suggestions = [
            _t("Tôi còn bao nhiêu ngày phép?"),
            _t("Nghỉ cưới được mấy ngày?"),
            _t("Tạo đơn nghỉ tuần sau"),
            _t("Ai trong nhóm đang nghỉ?"),
        ];
        this.state = useState({
            conversationId: null,
            messages: [],
            draft: "",
            isLoading: false,
            pendingAction: null,
            isActing: false, // đang chờ máy chủ xử lý nút trên thẻ
            error: null,
            notice: null, // lý do trợ lý không nhận câu hỏi, theo Settings
            isRateLimited: false,
        });
        this.inputRef = useRef("input");
        this.localId = 0;
        onMounted(() => {
            this.loadConfig();
            this.loadHistory();
        });
        onWillUnmount(() => clearTimeout(this.rateLimitTimer));
    }

    get isEmpty() {
        return !this.state.messages.length && !this.state.isLoading;
    }

    get remainingChars() {
        return this.maxChars - this.state.draft.length;
    }

    get isBlocked() {
        return Boolean(this.state.notice) || this.state.isRateLimited || Boolean(this.state.pendingAction);
    }

    get canSend() {
        const text = this.state.draft.trim();
        return !this.state.isLoading && !this.isBlocked && text.length > 0 && text.length <= this.maxChars;
    }

    // --- cấu hình của quản trị viên (HTA-07) ---------------------------------------

    async loadConfig() {
        try {
            const res = await rpc(CONFIG_ROUTE, {});
            if (res.status !== "ok") {
                return;
            }
            if (!res.data.assistant_enabled) {
                this.state.notice = _t("Trợ lý đang tạm tắt. Anh/chị có thể xem số dư và tạo đơn ở mục Time Off của Odoo.");
            } else if (!res.data.provider_configured) {
                this.state.notice = _t("Trợ lý chưa được cấu hình. Anh/chị vui lòng liên hệ quản trị viên.");
            } else {
                this.state.notice = null;
            }
        } catch {
            // Không đọc được cấu hình thì vẫn cho gửi: máy chủ kiểm tra lại ở chat/send.
        }
    }

    lockUntilRetry(seconds) {
        this.state.isRateLimited = true;
        clearTimeout(this.rateLimitTimer);
        this.rateLimitTimer = setTimeout(() => (this.state.isRateLimited = false), seconds * 1000);
    }

    // --- khôi phục phiên (REQ-CHAT-03) -------------------------------------------

    async loadHistory() {
        try {
            const res = await rpc(`${ROUTE}/history`, {});
            if (res.status !== "ok") {
                this.state.error = res.error?.message || this.genericError();
                return;
            }
            this.state.conversationId = res.data.conversation_id;
            this.state.messages = res.data.messages.map((m) => ({
                id: m.id,
                role: m.role,
                body: m.body,
                citations: m.citations || [],
            }));
            // Bản nháp còn hạn thì thẻ hiện lại và bấm được như trước khi tải lại trang (HTA-83).
            this.state.pendingAction = knownCard(res.data.pending_action);
        } catch (error) {
            this.state.error = this.networkError(error);
        }
    }

    // --- gửi câu hỏi (REQ-CHAT-02) -----------------------------------------------

    async send() {
        if (!this.canSend) {
            return;
        }
        const text = this.state.draft.trim();
        // Hiện tin của người dùng ngay, rồi mới chờ máy chủ (REQ-CHAT-02).
        this.pushMessage("user", text);
        this.state.draft = "";
        // t-model so với giá trị ở lần vẽ trước. Dán câu rồi Enter khi chưa kịp vẽ lại thì cả hai đều rỗng nên OWL
        // không đụng tới ô nhập, chữ cũ nằm lại: phải xóa thẳng (HTA-72).
        if (this.inputRef.el) {
            this.inputRef.el.value = "";
        }
        this.state.isLoading = true;
        this.state.error = null;
        try {
            const res = await rpc(`${ROUTE}/send`, {
                message: text,
                conversation_id: this.state.conversationId,
            });
            if (res.status === "ok") {
                const data = res.data;
                this.state.conversationId = data.conversation_id;
                this.pushMessage("assistant", data.answer, data.message_id, data.citations || []);
                this.state.pendingAction = knownCard(data.pending_action);
            } else {
                // Lỗi nhà cung cấp vẫn kèm conversation_id: tin của người dùng đã lưu ở máy chủ.
                if (res.error?.conversation_id) {
                    this.state.conversationId = res.error.conversation_id;
                }
                this.pushMessage("error", res.error?.message || this.genericError());
                if (res.error?.code === "RATE_LIMITED") {
                    // Câu này chưa được lưu: trả lại ô nhập để gửi lại khi hết giờ chờ.
                    this.state.draft = text;
                    this.lockUntilRetry(res.error.retry_after || 60);
                } else if (res.error?.code === "ASSISTANT_DISABLED") {
                    this.state.draft = text;
                    this.state.notice = res.error.message;
                }
            }
        } catch (error) {
            this.pushMessage("error", this.networkError(error));
        } finally {
            this.state.isLoading = false;
            this.focusInput();
        }
    }

    onKeydown(ev) {
        // Enter gửi, Shift+Enter xuống dòng.
        if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
            ev.preventDefault();
            this.send();
        }
    }

    useSuggestion(text) {
        this.state.draft = text;
        this.focusInput();
    }

    newConversation() {
        if (this.state.isLoading || this.state.isActing) {
            return;
        }
        // Phiên mới chỉ được tạo ở máy chủ khi gửi câu đầu tiên (conversation_id rỗng).
        this.state.conversationId = null;
        this.state.messages = [];
        this.state.pendingAction = null;
        this.state.error = null;
        this.loadConfig();
        this.focusInput();
    }

    // --- thẻ xác nhận (HTA-67, REQ-FUNC-04, REQ-FUNC-05) ---------------------------

    confirmPending() {
        const action = this.state.pendingAction;
        const { route, idKey } = CARDS[action.kind];
        return this.act(route, { [idKey]: action[idKey] }, (data) => this.successMessage(action, data));
    }

    cancelPending() {
        const action = this.state.pendingAction;
        if (action.kind === "withdraw_leave") {
            // Chưa ghi gì ở máy chủ nên chỉ cần gỡ thẻ.
            this.closeCard("assistant", _t("Đơn nghỉ được giữ nguyên."));
            return;
        }
        return this.act("cancel", { draft_id: action.draft_id }, () => _t("Đã hủy, chưa có đơn nào được gửi."));
    }

    async act(route, params, describe) {
        if (this.state.isActing) {
            return;
        }
        this.state.isActing = true;
        try {
            const res = await rpc(`${ROUTE}/${route}`, params);
            if (res.status === "ok") {
                this.closeCard("assistant", describe(res.data));
            } else if (FINAL_ERRORS.includes(res.error?.code)) {
                this.closeCard("error", res.error.message || this.genericError());
            } else {
                this.pushMessage("error", res.error?.message || this.genericError());
            }
        } catch (error) {
            this.pushMessage("error", this.networkError(error));
        } finally {
            this.state.isActing = false;
        }
    }

    closeCard(role, text) {
        this.state.pendingAction = null;
        this.pushMessage(role, text);
    }

    successMessage(action, data) {
        if (action.kind === "withdraw_leave") {
            return _t("Đã rút đơn nghỉ.");
        }
        // Loại phép không cần duyệt thì Odoo duyệt ngay khi tạo.
        const text = data.state === "confirm"
            ? _t("Đã gửi đơn nghỉ, đơn đang chờ duyệt.")
            : _t("Đã tạo đơn nghỉ.");
        const link = `[Mở đơn](${data.url})`;
        return splitLinks(link)[0].href ? `${text} ${link}` : text;
    }

    // --- tiện ích ----------------------------------------------------------------

    pushMessage(role, body, id = null, citations = []) {
        this.state.messages.push({ id: id || `local-${++this.localId}`, role, body, citations });
    }

    focusInput() {
        this.inputRef.el?.focus();
    }

    genericError() {
        return _t("Trợ lý tạm thời gặp sự cố. Anh/chị vui lòng thử lại sau.");
    }

    networkError(error) {
        // Bắt lỗi ở đây để Odoo không bật hộp thoại lỗi kỹ thuật cho người dùng.
        if (error instanceof ConnectionLostError) {
            return _t("Mất kết nối tới máy chủ. Anh/chị kiểm tra mạng rồi thử lại.");
        }
        return this.genericError();
    }
}
