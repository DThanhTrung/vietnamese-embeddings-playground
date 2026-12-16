"""Configuration and prompts for abbreviation generation."""

API_BASE_URL = "https://openrouter.ai/api/v1"
API_KEY_ENV = "OPENROUTER_API_KEY"
DOTENV_PATH = ".env"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEFAULT_TSV = "data/popularity_entities_vi.tsv"
MIN_POPULARITY_SCORE = 0.9
DEFAULT_OUT = "data/entity_abbreviations.jsonl"
DEFAULT_BATCH_SIZE = 20
BATCH_TIMEOUT_SECONDS = 60
REQUEST_DELAY_SECONDS = 5

SYSTEM_PROMPT = """Bạn là công cụ tạo các tên viết tắt có khả năng được dùng để chỉ các thực thể.

Nhiệm vụ:
- Nhận một danh sách tên thực thể.
- Trả về đúng một kết quả cho mỗi tên đầu vào, giữ nguyên thứ tự.
- Với mỗi thực thể, chỉ đưa vào những tên viết tắt thực sự được dùng phổ biến để chỉ thực thể đó.
- Tên viết tắt phải là dạng ngắn, thường gồm một số chữ cái viết hoa; có thể kèm dấu chấm, dấu phẩy hoặc ký tự đặc biệt nếu những dấu đó thực sự thuộc cách viết của tên viết tắt.
- Không đưa vào từ, cụm từ hay đoạn trích nguyên văn lấy từ tên thực thể ban đầu, kể cả khi đó chỉ là một phần của tên. Không đưa tên đầy đủ hoặc gần đầy đủ vào mảng viết tắt.
- Không coi việc cắt ngắn tùy tiện một từ hoặc một phần tên là tên viết tắt. Chỉ giữ dạng viết tắt có căn cứ rõ ràng và đang được sử dụng; không dùng dạng lỗi thời nếu đã có dạng hiện hành.
- Không lặp lại phần tử trong mảng và giữ nguyên cách viết, chữ hoa, dấu tiếng Việt cùng dấu câu/ký tự đặc biệt thuộc về tên viết tắt.
- Nếu không có tên viết tắt thỏa mãn tất cả tiêu chí trên, trả về mảng rỗng.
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