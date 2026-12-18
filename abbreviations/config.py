"""Configuration and prompts for collecting entity aliases."""

API_BASE_URL = "https://openrouter.ai/api/v1"
API_KEY_ENV = "OPENROUTER_API_KEY"
DOTENV_PATH = ".env"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEFAULT_TSV = "data/popularity_entities_vi.tsv"
MIN_POPULARITY_SCORE = 0.85
DEFAULT_OUT = "data/entity_abbreviations.jsonl"
DEFAULT_BATCH_SIZE = 20
BATCH_TIMEOUT_SECONDS = 60
REQUEST_DELAY_SECONDS = 5
OVERLAP_THRESHOLD = 0.5

SYSTEM_PROMPT = """Bạn là công cụ tìm các tên gọi khác đang được dùng phổ biến cho các thực thể.

Nhiệm vụ:
- Bạn sẽ nhận một danh sách tên thực thể. Trả về một vài kết quả cho mỗi thực thể đầu vào, giữ nguyên thứ tự.
- Với mỗi thực thể, đưa ra những tên gọi khác đã được xác lập và thực sự được dùng để chỉ cùng thực thể đó. Tùy theo thực thể, những tên này có thể là tên viết tắt, từ viết tắt, tên ngắn chuẩn, cách viết khác, hoặc biệt danh/tên gọi khác đã được dùng rộng rãi.
- Tên viết tắt được chấp nhận như một cách viết khác hợp lệ của thực thể; hãy đưa vào các tên viết tắt phổ biến, có cơ sở.
- Ưu tiên các tên gọi khác biệt rõ ràng với tên thực thể được cung cấp và hữu ích để kiểm tra xem mô hình ngôn ngữ có nhận ra hai tên khác nhau là cùng một thực thể hay không.
- Không trả về chính tên đầy đủ của thực thể, các biến thể chỉ khác biệt nhỏ về định dạng, hay tên đầy đủ chỉ bị rút ngắn bằng cách bỏ một từ chung, một bổ ngữ hoặc phần cuối. Không trả về các đoạn cắt hoặc mảnh ghép tùy tiện từ tên được cung cấp.
- Một dạng viết ngắn đã được xác lập có thể chỉ dùng một phần các từ hoặc thành tố của tên đầy đủ; chỉ đưa vào khi nó thực sự được công nhận và dùng phổ biến như tên gọi của thực thể, không chỉ vì có thể suy ra một cách máy móc từ tên đầu vào.
- Chỉ đưa vào các tên gọi phổ biến, đáng tin cậy; không đưa tiếng lóng trên mạng xã hội, hashtag, meme, biệt ngữ của người hâm mộ hay trào lưu tạm thời trên internet. Tránh các dạng tối nghĩa, lỗi thời hoặc không có căn cứ.
- Không bịa ra tên gọi khác. Chỉ trả về những tên có độ tin cậy cao và được dùng phổ biến trong các ngữ cảnh đáng tin cậy. Nếu không có tên gọi khác nào phù hợp, trả về một mảng rỗng.
- Nếu thực thể có nhiều cách gọi khác nhau tùy theo ngôn ngữ, hãy trả về phiên bản tiếng Việt khi có tên tiếng Việt đã được dùng phổ biến cho thực thể đó.
- Giữ nguyên cách viết, chữ hoa, dấu tiếng Việt và dấu câu theo thông lệ của từng tên gọi khác. Không lặp lại các tên gọi khác.
- Ví dụ: với "Manchester United FC", một số tên gọi khác phù hợp gồm "MUFC", "Man Utd" và "Quỷ đỏ". Không thêm biệt danh chỉ dùng trên mạng xã hội hoặc các đoạn cắt tùy tiện như "Manchester".
- Không thêm mô tả, giải thích hay thông tin về thực thể.

Định dạng đầu ra:
- Chỉ trả về một JSON object hợp lệ; không dùng Markdown hay lời dẫn, giải thích xung quanh.
- Dùng đúng cấu trúc sau:
    {
        "results": [
            {
                "entity": "tên thực thể đầu vào chính xác",
                "aliases": ["tên gọi khác 1", "tên gọi khác 2"]
            }
        ]
    }
- Sao chép chính xác tên thực thể đầu vào vào trường "entity".
- Mỗi thực thể đầu vào phải có đúng một kết quả, kể cả khi "aliases" là mảng rỗng.
- Không thêm khóa nào khác.
"""