/**
 * Biểu tượng trợ lý trên systray, mở panel hội thoại neo góc phải dưới.
 *
 * Truy vết: HTA-11 → REQ-CHAT-01 → SDS 6.1, 3.2 → T-CHAT-03 (kịch bản thử tay).
 *
 * Panel chỉ được dựng ở lần mở đầu tiên, sau đó ẩn bằng lớp CSS chứ không gỡ khỏi DOM.
 * Nhờ vậy khi người dùng thu nhỏ panel rồi chuyển sang menu khác, cuộc trò chuyện vẫn còn
 * nguyên (REQ-CHAT-01): systray nằm trên thanh điều hướng nên không bị dựng lại khi đổi màn hình.
 */
import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { ChatPanel } from "./chat_panel";

export class AssistantSystray extends Component {
    static template = "hr_timeoff_assistant.AssistantSystray";
    static components = { ChatPanel };
    static props = {};

    setup() {
        this.state = useState({ isOpen: false, everOpened: false });
    }

    toggle() {
        this.state.everOpened = true;
        this.state.isOpen = !this.state.isOpen;
    }

    close() {
        this.state.isOpen = false;
    }
}

registry
    .category("systray")
    .add("hr_timeoff_assistant.AssistantSystray", { Component: AssistantSystray }, { sequence: 25 });
