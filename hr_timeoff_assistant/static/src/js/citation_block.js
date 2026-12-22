/**
 * Khối nguồn dưới câu trả lời của trợ lý.
 *
 * Truy vết: HTA-11 → REQ-RAG-02 → SDS 6.1 (CitationBlock), 7.4 (``citations[]``).
 *
 * Mỗi nguồn có dạng ``{chunk_id, title, page}`` theo SDS 7.4. Hiện tại ``chat/send`` chưa trả
 * nguồn nào; HTA-16 (RAG) sẽ điền và quyết định liên kết mở tài liệu trong Odoo.
 */
import { Component } from "@odoo/owl";

export class CitationBlock extends Component {
    static template = "hr_timeoff_assistant.CitationBlock";
    static props = { citations: Array };
}
