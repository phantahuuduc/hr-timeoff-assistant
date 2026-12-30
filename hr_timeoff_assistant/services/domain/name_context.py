"""Rút gọn chức danh, người thân và lý do nghỉ quanh một cái tên (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-SEC-01, REQ-FUNC-04, BR-03 → SDS 5.4.3 → T-SEC-10.

``people_mention.py`` và ``request_for_other.py`` so mẫu câu quanh tên người. Bốn thứ làm các mẫu đó sai:

- Chức danh đứng trước tên: "tôi là trưởng phòng Trần Minh An" cũng là tự xưng như "tôi là Trần Minh An".
- Tên người thân: "con tôi tên Bình ốm" không phải tự xưng, dù công ty có người tên Bình.
- Người được nhắc tới mà không nêu tên: "trưởng phòng", "sếp tôi", "anh ấy" (``PERSON_BY_ROLE``).
- Lý do nghỉ: "nghỉ 25/01 vì đám cưới của chị Hà" là đơn của người hỏi, không phải hỏi dữ liệu của Hà.
"""

from __future__ import annotations

import re
import unicodedata

OTHER = "Người Khác"  # hai chữ viết hoa, để luật nhận tên viết hoa cũng nhận ra
RELATIVE = "Người Nhà"

SURNAMES = frozenset(
    "nguyễn trần lê phạm hoàng huỳnh phan vũ võ đặng bùi đỗ hồ ngô dương lý đinh trương đoàn trịnh lương "
    "nguyen tran pham hoang huynh vu vo dang bui ngo duong dinh truong doan trinh luong".split())
_WORD = r"[^\W\d_]+"
# Liệt kê từng chữ vì khoảng À-Ỹ của Unicode xen cả chữ thường. ``(?-i:…)`` để chữ hoa giữ nguyên nghĩa.
_UPPER = "".join(chr(code) for code in range(0x41, 0x1EFA) if chr(code).isupper() and chr(code).isalpha())
CAPITALISED = rf"(?-i:[{_UPPER}])[^\W\d_]*"
_TITLE = r"(?:(?:anh|chị|chi|em|cô|chú|bác|ông|bà|sếp|sep)\s+)"


def _any(phrases: str) -> str:
    """Các cụm cách nhau bằng dấu phẩy, cụm dài đứng trước."""
    return "(?:%s)" % "|".join(
        r"\s+".join(phrase.split()) for phrase in sorted(phrases.split(","), key=len, reverse=True))


# --- chức danh -----------------------------------------------------------------
# "quản lý" là một cụm liền, để chữ "lý" không bị đọc thành họ Lý.
_JOB = _any(
    "trưởng,phó,tổng,giám đốc,quản lý,quản trị,quản trị viên,kế toán,thủ quỹ,thư ký,trợ lý,nhân viên,chuyên viên,"
    "chuyên gia,kỹ sư,kỹ thuật viên,kiến trúc sư,lập trình viên,kiểm thử viên,thực tập sinh,cộng tác viên,công nhân,"
    "bảo vệ,lễ tân,tài xế,lái xe,chủ tịch,nhân sự,hành chính,điều hành,leader,lead,manager,director,ceo,cto,cfo,coo,hr,"
    "admin,dev,tester,truong,pho,giam doc,quan ly,ke toan,thu ky,tro ly,nhan vien,chuyen vien,ky su,nhan su")
_JOB_DETAIL = _any(
    "cao cấp,cấp cao,mới,chính,kinh doanh,tài chính,kế hoạch,kỹ thuật,marketing,sales,sale,it,lương,tổng hợp,dự án,"
    "sản phẩm,phần mềm,kiểm toán,truyền thông,đào tạo,pháp chế,kinh doanh")
_DEPARTMENT = _any("phòng,ban,bộ phận,khối,nhóm,team,đội,tổ,trung tâm,phong,nhom,bo phan")
# Gặp các chữ này thì phần sau không còn là tên phòng nữa: "trưởng phòng của An", "trưởng phòng muốn xem đơn của An".
_NOT_A_DEPARTMENT = _any(
    "của,cua,cho,với,voi,và,va,là,la,duyệt,duyet,tên,ten,dưới,thay,có,co,muốn,muon,xin,nghỉ,nghi,còn,con,hỏi,hoi,xem,"
    "nhờ,nho,được,duoc,tôi,toi,mình,minh,khi,vì,vi,để,de,thì,thi,cần,can,đơn,don,phép,phep,công ty,chi nhánh,cửa hàng,"
    "khám,đường,bảo,báo,gọi,gặp,hay,hoặc,nhưng,mà,rồi,này,đó,mai,không,chưa,đã,đang,sẽ")
_JOB_TITLE = (
    rf"(?<!\w)(?P<job>{_JOB}(?:\s+(?:{_JOB}|{_JOB_DETAIL}))*"
    rf"(?:\s+{_DEPARTMENT}(?:\s+(?!{_NOT_A_DEPARTMENT}(?!\w)){_WORD}){{0,4}}?)?(?:\s+(?:{_JOB}|{_JOB_DETAIL}))*)")
_SURNAME = "(?:%s|le|do|ho|ly)" % "|".join(sorted(SURNAMES))
_CAP_SURNAME = "(?-i:%s)" % "|".join(sorted(word.capitalize() for word in SURNAMES))
# Họ ít khi trùng chữ thường, để nhận cả khi viết thường: "giám đốc nguyễn văn tèo".
_CLEAR_SURNAME = "(?:nguyễn|trần|lê|phạm|hoàng|huỳnh|bùi|ngô|trịnh|nguyen|tran|pham|hoang|huynh|bui|trinh)"
_NAME = (rf"(?:(?:{_SURNAME}\s+)?{OTHER}(?!\w)|{_CAP_SURNAME}(?:\s+{CAPITALISED}){{1,3}}"
         rf"|{_CLEAR_SURNAME}\s+{_WORD}\s+{_WORD})")
_JOB_THEN_NAME = re.compile(rf"{_JOB_TITLE}[\s\-–:(]+(?P<title>{_TITLE}?){_NAME}", re.IGNORECASE)
# "Tôi là trưởng phòng, Trần Minh An, ...": sau tên phải hết ý. "Tôi là trưởng phòng, An nghỉ ngày nào" thì không.
_JOB_COMMA_NAME = re.compile(
    rf"(?P<is>(?<!\w)(?:là|la)\s+){_JOB_TITLE}\s*,\s*{_TITLE}?{_NAME}(?=\s*(?:[,.!?;)\n]|$))", re.IGNORECASE)
# "trợ lý giám đốc Hà", "thư ký chị Hà": người giúp việc cho Hà, không phải Hà.
_HELPER = re.compile(r"(?:trợ lý|thư ký|tro ly|thu ky)(?P<rest>\s+\S.*)?$", re.IGNORECASE | re.DOTALL)


def drop_job_titles(marked: str) -> str:
    """"trưởng phòng Trần Minh An" → ``OTHER``, để các mẫu câu về tên áp dụng được cả khi có chức danh."""
    def shorten(match: re.Match) -> str:
        helper = _HELPER.match(match["job"])
        if helper and (helper["rest"] or match["title"]):
            return f"trợ lý {OTHER}"
        return OTHER

    marked = _JOB_COMMA_NAME.sub(lambda match: match["is"] + OTHER, marked)
    return _JOB_THEN_NAME.sub(shorten, marked)


# --- người không nêu tên --------------------------------------------------------
def _with_plain(phrases: str) -> str:
    """Như ``_any``, thêm bản không dấu của từng cụm."""
    plain = "".join(c for c in unicodedata.normalize("NFD", phrases.replace("đ", "d")) if not unicodedata.combining(c))
    return _any(",".join(sorted({*phrases.split(","), *plain.split(",")})))


_BY_ROLE = _with_plain(
    "sếp,cấp trên,quản lý,lãnh đạo,trưởng phòng,trưởng nhóm,trưởng ban,trưởng bộ phận,phó phòng,phó nhóm,phó ban,"
    "phó giám đốc,tổng giám đốc,phó tổng giám đốc,giám đốc,chủ tịch,kế toán,kế toán trưởng,thư ký,lễ tân,bảo vệ,"
    "thực tập sinh,leader,team leader,team lead,manager,anh ấy,chị ấy,cô ấy,ông ấy,bà ấy,bạn ấy,em ấy,anh ta,cô ta,"
    "người đó,người ấy")
_FIELD = _with_plain(
    "kinh doanh,nhân sự,kế toán,kỹ thuật,hành chính,hành chính nhân sự,marketing,it,bán hàng,sản xuất,tài chính,dự án,"
    "phát triển,vận hành,kho,mua hàng,chăm sóc khách hàng")
# Người khác trong công ty, gọi bằng chức danh hay đại từ: "trưởng phòng kinh doanh", "sếp của tôi", "anh ấy".
PERSON_BY_ROLE = (
    rf"(?:{_BY_ROLE}(?:\s+(?:(?:phòng|bộ phận|nhóm|phong|bo phan|nhom)\s+)?{_FIELD})?"
    r"(?:\s+(?:của\s+|cua\s+)?(?:tôi|mình|em|toi|minh))?)")

# --- người thân ----------------------------------------------------------------
_ME = r"(?:tôi|toi|mình|minh|em|tớ|tui|cháu)"
_KIN = _any(
    "con,con trai,con gái,con đầu lòng,con út,cháu nội,cháu ngoại,vợ,chồng,bố,mẹ,má,cha,ba mẹ,bố mẹ,bố vợ,mẹ vợ,"
    "bố chồng,mẹ chồng,em trai,em gái,anh trai,chị gái,anh rể,chị dâu,em dâu,em rể,em họ,anh họ,chị họ,anh ruột,"
    "chị ruột,em ruột,ông nội,ông ngoại,bà nội,bà ngoại,dì,mợ,thím,bé,nhóc,cháu bé,bạn thân,bạn gái,bạn trai,người yêu,"
    "hàng xóm,người nhà,người thân,người bạn,vo,chong,me,con trai,con gai")
# "anh tôi tên Bình" là anh ruột, còn "chào anh tôi tên Bình" là đang gọi người nghe.
_MAYBE_KIN = _any("anh,chị,em,bạn,ba,ông,bà,cô,chú,bác,cháu,cậu")
_GREETED = r"(?<!chào )(?<!chao )(?<!thưa )(?<!dạ )(?<!vâng )(?<!nhờ )(?<!báo )(?<!ơi )(?<!hi )(?<!hello )(?<!ơn )"
_OWNER = rf"(?:\s+(?:của\s+|cua\s+|nhà\s+)?{_ME})"
_CALLED = r"(?:\s+(?:tên\s+là|ten\s+la|tên|ten|là|la))"
_THEIR_NAME = rf"(?:{_TITLE}|bé\s+)?(?:(?:{_SURNAME}\s+)?{OTHER}(?!\w)|{CAPITALISED}(?:\s+{CAPITALISED}){{0,3}})"
_KIN_NAMED = re.compile(
    rf"(?<!\w)(?:{_KIN}{_OWNER}?{_CALLED}\s+{_THEIR_NAME}|{_GREETED}{_MAYBE_KIN}{_OWNER}{_CALLED}\s+{_THEIR_NAME}"
    rf"|{_KIN}{_OWNER}?\s+{_TITLE}?(?:{_SURNAME}\s+)?{OTHER}(?!\w))", re.IGNORECASE)


def hide_relatives(marked: str) -> str:
    """"con tôi tên Bình", "vợ tôi là Hà" → ``RELATIVE``: tên người thân, không phải tên người hỏi."""
    return _KIN_NAMED.sub(RELATIVE, marked)


# --- lý do nghỉ ----------------------------------------------------------------
_LEAVE = re.compile(r"(?<!\w)(?:đơn|nghỉ|nghi|phép|off)(?!\w)", re.IGNORECASE)
_REASON_WORD = _any(
    "vì,do,tại,bởi,lý do,lí do,để,đưa,đón,lo,dự,thăm,chăm,giao,bàn giao,gửi,dọn,tổ chức,chuẩn bị,đám,tiệc,cưới,"
    "ăn hỏi,sinh nhật,tang,viếng,giỗ,thôi nôi,đầy tháng,tân gia,khai trương,tốt nghiệp,kỷ niệm,việc nhà,việc riêng,"
    "báo,đã báo,họp,hẹn,vi dam,dam cuoi,dam tang,sinh nhat,ly do")
_REASON = re.compile(
    rf"(?<!\w)(?:{_REASON_WORD}|làm(?!\s+(?:giúp\s+|hộ\s+|cho\s+\w+\s+)?(?:một\s+)?đơn)"
    r"|đi(?!\s*(?:[.!?,]|$|cho|nhé|nha|với)))(?!\w)", re.IGNORECASE)
# "Chị Hà nghỉ 25/01 nên tôi nghỉ 26/01": cả vế trước chữ "nên" là lý do.
_SO_I = re.compile(rf"^[^.;!?\n]*?(?<!\w)(?:cho\s+)?nên\s+(?={_ME}(?!\w)|cho\s+{_ME}(?!\w)|xin|muốn)", re.IGNORECASE)
_CLAUSE_END = re.compile(rf"[,.;!?\n]|(?<!\w)(?:nên|cho nên|thì|{_ME})(?!\w)", re.IGNORECASE)


def without_reason(text: str) -> str:
    """Bỏ phần lý do. Đã xin nghỉ rồi mới nêu lý do thì phần sau đều là lý do; nêu lý do trước thì chỉ bỏ vế đó."""
    text = _SO_I.sub("", text)
    kept, start = "", 0
    while reason := _REASON.search(text, start):
        kept += text[start:reason.start()]
        if _LEAVE.search(kept):
            return kept
        end = _CLAUSE_END.search(text, reason.end())
        if not end:
            return kept
        start = end.start()
    return kept + text[start:]
