/**
 * Tách liên kết nội bộ trong câu trả lời của trợ lý.
 *
 * Truy vết: HTA-26 → REQ-APPR-03 → SDS 6.2.
 *
 * Chỉ nhận ``[chữ](/odoo/<màn hình>)`` hoặc ``[chữ](/odoo/<màn hình>/<số>)``. Mọi dạng khác (trang ngoài,
 * ``javascript:``, ``..``) giữ nguyên là chữ, vì câu trả lời có thể do mô hình viết.
 */
const LINK = /\[([^[\]\n]{1,80})\]\((\/odoo\/[a-z][a-z0-9-]*(?:\/\d+)?)\)/g;

/**
 * @param {string} text
 * @returns {{ text: string, href?: string }[]} các đoạn theo đúng thứ tự
 */
export function splitLinks(text) {
    const parts = [];
    let last = 0;
    for (const match of String(text ?? "").matchAll(LINK)) {
        if (match.index > last) {
            parts.push({ text: text.slice(last, match.index) });
        }
        parts.push({ text: match[1], href: match[2] });
        last = match.index + match[0].length;
    }
    if (last < String(text ?? "").length) {
        parts.push({ text: String(text).slice(last) });
    }
    return parts;
}
