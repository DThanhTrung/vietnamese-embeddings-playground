"""
Định nghĩa các NHÓM ĐỐI TƯỢNG và các THUỘC TÍNH MÃ/TỪ VIẾT TẮT trên Wikidata.

Mỗi nhóm là một tập các class (lớp đối tượng), được tham chiếu bằng QID.
Wikidata cho phép truy vấn "instance of + subclass of*" qua mẫu:
    ?item wdt:P31/wdt:P279* wd:<QID-của-class>
nghĩa là "lấy mọi thực thể là (trực tiếp hoặc gián tiếp qua lớp con) một
thể hiện của class đó", ví dụ một trường đại học là instance of `university`.

Mỗi hàng config giải thích QID thuộc nhóm gì, dễ theo dõi/dễ thêm bớt.
"""

# ---------------------------------------------------------------------------
# CÁC NHÓM ĐỐI TƯỢNG
# Mỗi phần tử: (Tên hiển thị bằng tiếng Việt, mô tả ngắn, [list các QID class]).
# Muốn thêm nhóm mới chỉ cần thêm một tuple; script tự sinh SPARQL.
# ---------------------------------------------------------------------------
TEST_ENTITY_GROUPS = [
    ("organization",
    "Tổ chức nói chung",
    "Lớp gốc organization (gồm công ty, cơ quan, đoàn thể, viện, hiệp hội...).",
    ["Q43229"])
]

ENTITY_GROUPS = [
    # Nhóm "Tổ chức nói chung". Q43229 = organization (lớp cha của nhiều tổ
    # chức: công ty, cơ quan, đoàn thể...). Lọc theo class này sẽ bắt được
    # rất nhiều thực thể có mã/tên viết tắt.
    ("organization",
     "Tổ chức nói chung",
     "Lớp gốc organization (gồm công ty, cơ quan, đoàn thể, viện, hiệp hội...).",
     ["Q43229"]),

    ("government_agency",
     "Cơ quan chính phủ",
     "Q327333 = government agency (bộ, tổng cục, cơ quan nhà nước).",
     ["Q327333"]),

    ("ngo",
     "Tổ chức phi chính phủ",
     "Q79913 = non-governmental organization (NGO).",
     ["Q79913"]),

    (
        "stock_exchange",
        "Sàn giao dịch",
        "Q11691 = stock_exchange (NYSE, NASDAQ, HOSE)",
        ["Q11691"],
    ),

    ("disease",
     "Bệnh lý",
     "Q12136 = disease (bệnh, rối loạn; mã thường dùng ICD/OMM/HGNC...).",
     ["Q12136"]),

    ("university",
     "Trường đại học",
     "Q3918 = university.",
     ["Q3918"]),

    ("scientific_journal",
     "Tạp chí khoa học",
     "Q5633421 = scientific journal (dùng tên viết tắt chuẩn ISO 4 P1160).",
     ["Q5633421"]),

    ("airline",
     "Hãng hàng không",
     "Q46970 = airline (dùng mã IATA P229, mã ICAO P230).",
     ["Q46970"]),

    ("sports_club",
     "Câu lạc bộ thể thao",
     "Q847017 = sports club (dùng tên viết tắt P1813).",
     ["Q847017"]),

    ("airport",
     "Sân bay",
     "Q1248784 = airport (dùng mã IATA P238).",
     ["Q1248784"]),

    ("company",
     "Công ty nói chung",
     "Q783794 = company.",
     ["Q783794"]),

    ("public_company",
     "Công ty niêm yết (đại chúng)",
     "Q891723 = public company / listed company (dùng mã niêm yết P249).",
     ["Q891723"]),
]

# ---------------------------------------------------------------------------
# CÁC THUỘC TÍNH MÃ / TỪ VIẾT TẮT
# Mỗi phần tử: (QID thuộc tính, Tên tiếng Việt, mô tả).
# Đây CHỈ là metadata (tên + mô tả); thuộc tính nào dùng cho nhóm nào được
# quyết định bởi bảng GROUP_PROPERTIES bên dưới.
# ---------------------------------------------------------------------------
ABBREVIATION_PROPERTIES = [
    # P1813: tên viết tắt / short name (thuộc tính "từ viết tắt" phổ quát nhất)
    ("P1813", "Tên viết tắt", "short name — dùng chung; chỉ nhận bản tiếng Anh / không ngôn ngữ."),
    # P1160: ISO 4 abbreviation (tạp chí khoa học)
    ("P1160", "Tên viết tắt ISO 4", "ISO 4 abbreviation — tên viết tắt chuẩn ISO 4 của tạp chí khoa học."),
    # P246: element symbol (nguyên tố hóa học)
    ("P246", "Ký hiệu nguyên tố", "element symbol — VD: H, He, Li."),
    # P274: chemical formula (nguyên tố/hợp chất hóa học)
    ("P274", "Công thức hóa học", "chemical formula — VD: H2O, NaCl."),
    # P233: canonical SMILES (nguyên tố/hợp chất hóa học)
    ("P233", "Canonical SMILES", "canonical SMILES — VD: O, CCO, C1CCCCC1."),
    # P229: IATA airline designator (hãng hàng không)
    ("P229", "Mã hãng bay IATA", "IATA airline designator — VD: VN, QH."),
    # P230: ICAO airline designator (hãng hàng không)
    ("P230", "Mã hãng bay ICAO", "ICAO airline designator — VD: HVN, BAV."),
    # P238: IATA airport code (sân bay)
    ("P238", "Mã sân bay IATA", "IATA airport code — VD: SGN, HAN."),
    # P249: mã niêm yết sàn chứng khoán (công ty đại chúng)
    ("P249", "Mã niêm yết chứng khoán", "ticker symbol / mã giao dịch sàn chứng khoán."),
    # P498: ISO 4217 currency code (đơn vị tiền tệ)
    ("P498", "Mã tiền tệ ISO 4217", "ISO 4217 currency code — VD: VND, USD, EUR."),
    # P298: ISO 3166-1 alpha-3 (quốc gia)
    ("P298", "Mã quốc gia ISO alpha-3", "ISO 3166-1 alpha-3 — VD: VNM, USA."),
    # P984: IOC country code (quốc gia, dự giải thể thao)
    ("P984", "Mã IOC", "IOC country code — mã quốc gia dự các giải thể thao, VD: VIE, USA."),
    # P424: Wikimedia language code (ngôn ngữ)
    ("P424", "Mã ngôn ngữ", "Wikimedia language code — VD: vi, en."),
    # P300: ISO 3166-2 (mã đơn vị hành chính cấp dưới)
    ("P300", "Mã ISO 3166-2", "ISO 3166-2 — mã đơn vị hành chính cấp dưới, VD: VN-HN."),
]


# ---------------------------------------------------------------------------
# ÁNH XẠ NHÓM -> THUỘC TÍNH
# Thuộc tính được chọn THEO nhóm thực thể (mỗi nhóm chỉ cào các PID của nó),
# thay vì lấy tích Đề-các của toàn bộ thực thể × toàn bộ thuộc tính như trước.
# ---------------------------------------------------------------------------
GROUP_PROPERTIES = {
    "airline": ["P229", "P230"],
    "sports_club": ["P1813"],
    "organization": ["P1813"],
    "government_agency": ["P1813"],
    "ngo": ["P1813"],
    "company": ["P1813"],
    "public_company": ["P249"],
    "stock_exchange": ["P1813", "P249"],
    "university": ["P1813"],
    "scientific_journal": ["P1160"],
    "airport": ["P238"],
    "disease": ["P1813"],
}

# ---------------------------------------------------------------------------
# Cài đặt giao thức request (xem file README).
# ---------------------------------------------------------------------------
SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

# User-Agent do Wikidata YÊU CẦU: phải mô tả contact để tránh bị chặn 403.
# Nên đặt địa chỉ email/URL thật của bạn.
USER_AGENT = "vietnamese-embeddings-playground/0.1 (contact: 24020001@vnu.edu.vn)"

# Khoảng nghỉ giữa 2 request (giây) — đảm bảo không quá 1-2 request/giây.
DEFAULT_SLEEP_SECONDS = 2.0

# Kích thước mỗi trang kết quả cho mỗi (nhóm) query — giữ nhỏ để tránh
# endpoint trả về lỗi quá thời gian 60 giây.
DEFAULT_PAGE_SIZE = 4000

# Số trang tối đa mỗi nhóm (bảo vệ chạy quá lâu). None = không giới hạn.
DEFAULT_MAX_PAGES = 5

# Đo độ nổi tiếng qua sitelinks (chủ yếu là số bài Wikipedia trỏ về thực thể).
# Chỉ giữ thực thể có số sitelinks >= ngưỡng này...
DEFAULT_MIN_SITELINKS = 30
# ...nhưng tối đa không quá số thực thể nổi tiếng nhất (top-N khi sắp xếp).
DEFAULT_MAX_POPULAR_ENTITIES = 800
# Nếu sau khi lọc sitelinks được ít hơn mức này, lấy bù đến đủ số thực thể
# có sitelinks cao nhất (top-N), hoặc lấy hết nếu có ít hơn.
DEFAULT_MIN_POPULAR_COUNT = 200