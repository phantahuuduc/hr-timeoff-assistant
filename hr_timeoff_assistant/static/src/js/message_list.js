/**
 * Vùng cuộn hiển thị tin nhắn và chỉ báo đang xử lý.
 *
 * Truy vết: HTA-11 → REQ-CHAT-02 → SDS 6.1 (MessageList, MessageBubble, TypingIndicator).
 *
 * Nội dung trả lời do mô hình sinh ra là dữ liệu không tin cậy: chỉ hiển thị bằng ``t-esc``
 * (OWL tự thoát ký tự HTML), không bao giờ dùng ``t-out`` với ``markup``. Liên kết mở đơn (HTA-26)
 * tách ở ``message_links.js``: chỉ nhận đường dẫn nội bộ ``/odoo/…``.
 */
import { Component, useEffect, useRef } from "@odoo/owl";
import { CitationBlock } from "./citation_block";
import { ConfirmationCard } from "./confirmation_card";
import { splitLinks } from "./message_links";

export class MessageList extends Component {
    static template = "hr_timeoff_assistant.MessageList";
    static components = { CitationBlock, ConfirmationCard };
    static props = {
        messages: Array,
        isLoading: Boolean,
        pendingAction: { type: [Object, { value: null }] },
        isActing: Boolean,
        onConfirm: Function,
        onCancel: Function,
    };

    setup() {
        this.splitLinks = splitLinks;
        this.scrollRef = useRef("scroll");
        // Có tin mới hoặc bắt đầu chờ thì cuộn xuống cuối.
        useEffect(
            () => {
                const el = this.scrollRef.el;
                if (el) {
                    el.scrollTop = el.scrollHeight;
                }
            },
            () => [this.props.messages.length, this.props.isLoading, this.props.pendingAction]
        );
    }
}
