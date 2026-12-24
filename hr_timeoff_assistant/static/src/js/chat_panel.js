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
 * Bất biến của SDS 6.2 "có ``pendingAction`` thì khóa ô nhập" chưa bật ở đây: thẻ xác nhận là việc
 * của HTA-23. Khóa ô nhập mà chưa có thẻ để bấm thì người dùng bị kẹt, nên hai việc đi cùng nhau.
 */
import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { ConnectionLostError, rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";
import { MessageList } from "./message_list";

const ROUTE = "/hr_timeoff_assistant/chat";
const CONFIG_ROUTE = "/hr_timeoff_assistant/config/public";
// Khớp MAX_MESSAGE_CHARS của chat_controller.py (SDS 7.3). Máy chủ vẫn kiểm lại.
export const MAX_MESSAGE_CHARS = 2000;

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
        return Boolean(this.state.notice) || this.state.isRateLimited;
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
                this.state.pendingAction = data.pending_action || null;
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
        if (this.state.isLoading) {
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
