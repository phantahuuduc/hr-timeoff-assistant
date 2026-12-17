# -*- coding: utf-8 -*-
"""FakeLlmClient: thay hoàn toàn lớp gọi mô hình trong test tự động (mục 1, T-OPS-02).

Mỗi lượt `generate` lấy một kịch bản định sẵn theo thứ tự:
  - dict  -> trả về như phản hồi của mô hình
  - Exception (lớp hoặc thể hiện) -> ném ra, dùng giả lập timeout / 401 / 429
Không có kết nối mạng nào ở đây.
"""


class FakeApiError(Exception):
    def __init__(self, kind, status=None):
        super().__init__(kind)
        self.kind = kind          # 'timeout' | 'auth' | 'rate_limit'
        self.status = status


def timeout_error():
    return FakeApiError('timeout')


def auth_error():
    return FakeApiError('auth', 401)


def rate_limit_error():
    return FakeApiError('rate_limit', 429)


def text(content, sources=None):
    return {'type': 'text', 'content': content, 'sources': sources or []}


def tool_call(name, **arguments):
    return {'type': 'tool_call', 'name': name, 'arguments': arguments}


def intent(label):
    return {'type': 'intent', 'label': label}


class FakeLlmClient:
    def __init__(self, script=None, default=None):
        self.script = list(script or [])
        self.default = default or text('Phản hồi giả lập.')
        self.calls = []            # mọi lời gọi, để test kiểm tra prompt cuối

    def generate(self, messages, tools=None, **kwargs):
        self.calls.append({'messages': messages, 'tools': tools, 'kwargs': kwargs})
        item = self.script.pop(0) if self.script else self.default
        if isinstance(item, BaseException) or (isinstance(item, type) and issubclass(item, BaseException)):
            raise item
        return item

    # tên khác mà module có thể dùng
    chat = generate
    complete = generate

    def last_prompt(self):
        """Toàn bộ nội dung gửi đi ở lần gọi cuối, dạng chuỗi (để quét khóa nhạy cảm)."""
        return repr(self.calls[-1]['messages']) if self.calls else ''

    @property
    def call_count(self):
        return len(self.calls)
