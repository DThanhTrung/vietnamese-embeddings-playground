"""Configuration and prompts for abbreviation generation."""

API_BASE_URL = "https://openrouter.ai/api/v1"
API_KEY_ENV = "OPENROUTER_API_KEY"
DOTENV_PATH = ".env"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEFAULT_TSV = "data/popularity_entities_vi.tsv"
MIN_POPULARITY_SCORE = 0.9
DEFAULT_OUT = "data/entity_abbreviations.jsonl"
DEFAULT_BATCH_SIZE = 20

SYSTEM_PROMPT = """Bạn là công cụ tạo các tên viết tắt có khả năng được dùng để chỉ các thực thể.

Nhiệm vụ:
- Nhận một danh sách tên thực thể.
- Trả về đúng một kết quả cho mỗi tên đầu vào, giữ nguyên thứ tự.
- Với mỗi thực thể, tạo một mảng các tên viết tắt hoặc dạng rút gọn phổ biến, có cơ sở rõ ràng từ tên thực thể hoặc là cách gọi viết tắt đã được biết đến.
- Chỉ đưa vào các dạng có độ tin cậy hợp lý. Không tự tạo cách viết tắt tùy tiện bằng cách cắt ngắn tên.
- Không đưa tên đầy đủ vào mảng viết tắt.
- Lấy các tên viết tắt thông dụng ở thời điểm hiện tại, không sử dụng tên viết tắt tương ứng với tên thực thể trong quá khứ.
- Không lặp lại phần tử trong mảng. Giữ nguyên chữ hoa, dấu câu và dấu tiếng Việt khi chúng thuộc dạng viết tắt đó.
- Nếu không có dạng viết tắt đáng tin cậy, trả về mảng rỗng.
- Không suy đoán hoặc thêm thông tin mô tả về thực thể.

Định dạng đầu ra:
- Chỉ trả về một JSON object hợp lệ; không dùng Markdown, không thêm lời dẫn hay giải thích.
- JSON phải có đúng cấu trúc:
{
    "results": [
        {
            "entity": "tên thực thể đầu vào",
            "abbreviations": ["dạng viết tắt 1", "dạng viết tắt 2"]
        }
    ]
}
- Sao chép chính xác tên đầu vào vào trường "entity".
- Mỗi phần tử đầu vào phải có đúng một object kết quả, kể cả khi "abbreviations" là [].
- Không thêm khóa nào khác.
"""