# Báo cáo tiến độ thu thập dữ liệu

## Chọn thực thể và thu thập tài liệu tiếng Việt

> **Mục tiêu:** xây dựng tập dữ liệu ban đầu gồm các cặp **thực thể - tên viết tắt**, có bằng chứng tên viết tắt xuất hiện trong nội dung tài liệu.

---

## 1. Tóm tắt quy trình

- **Chọn thực thể:** chuẩn hóa số lượt xem và số thuộc tính theo quantile, kết hợp có trọng số, lọc ngưỡng độ nổi tiếng **≥ 0,9**, thu được **342 thực thể**.
- **Thu thập tài liệu:** ghi nhận **5.483 bài viết**, trong đó **2.426 bài tiếng Việt (44,2%)**.
- **Tải nội dung trang:** xử lý **2.426 URL**, tải thành công **1.807 trang (74,5%)**; **619 URL (25,5%)** lỗi trong **165 thực thể**.
- **Độ phủ thực thể:** trong **339 thực thể** có trong kết quả thu thập, **189 thực thể (55,8%)** có ít nhất một bài tiếng Việt.
- **Tên viết tắt:** **125 thực thể** có ít nhất một tên viết tắt do LLM liệt kê, tương đương khoảng **66,1%** trong số thực thể có bài tiếng Việt; nhóm này có **1.857 bài tiếng Việt**.

---

## 2. Pipeline xử lý

### Bước 1. Chọn thực thể theo độ nổi tiếng

- **Công việc chính:** Thu thập thực thể theo từng nhóm, tối đa **40.000 thực thể mỗi nhóm**; chỉ giữ thực thể có bài Wikipedia tiếng Việt. Kết hợp có trọng số số lượt xem và số thuộc tính để tính điểm độ nổi tiếng.
- **Đầu ra:** Danh sách thực thể kèm các chỉ số đầu vào và điểm độ nổi tiếng.

### Bước 2. Thu thập tên viết tắt

- **Công việc chính:** Gọi API LLM để liệt kê tên viết tắt cho từng thực thể. Một thực thể có thể không có tên viết tắt, có một hoặc có nhiều tên viết tắt.
- **Đầu ra:** Danh tên viết tắt riêng, gắn với thực thể tương ứng. Các tên viết tắt do mô hình đề xuất sẽ được kiểm tra lại bằng nội dung tài liệu ở các bước sau.

### Bước 3. Tìm và lưu URL tài liệu

- **Công việc chính:** Dùng Brave Search tìm bài viết liên quan đến từng thực thể và lưu đường dẫn URL đầy đủ.
- **Đầu ra:** Các đường dẫn kèm một số metadata ứng với từng thực thể.

### Bước 4. Thu thập nội dung và xác minh tên viết tắt

- **Công việc chính:** Truy cập các URL đã thu thập, trích xuất phần nội dung chính của trang và kiểm tra tên viết tắt từ bước 2.
- **Đầu ra:** Bộ dữ liệu ban đầu gồm các cặp thực thể – tên viết tắt đã được đối chiếu với nội dung tài liệu.

---

## 3. Kết quả quá trình chọn thực thể

### 3.1. Tín hiệu dùng để tính độ nổi tiếng

| Tín hiệu                  | Ý nghĩa                                   | Xử lý                                                            |
| ------------------------- | ----------------------------------------- | ---------------------------------------------------------------- |
| Số lượt xem bài viết Wiki | Mức độ được quan tâm qua lượt truy cập    | Chuẩn hóa theo quantile để giảm ảnh hưởng của giá trị ngoại lai. |
| Số thuộc tính             | Mức độ phong phú thuộc tính trên Wikidata | Chuẩn hóa theo quantile để giảm ảnh hưởng của giá trị ngoại lai. |
| Điểm độ nổi tiếng         | Kết hợp hai tín hiệu                      | Cộng có trọng số sau khi chuẩn hóa.                              |

### 3.2. Kết quả chọn

| Tiêu chí                 |   Kết quả |
| ------------------------ | --------: |
| Ngưỡng điểm độ nổi tiếng | **≥ 0,9** |
| Số thực thể được chọn    |   **342** |

---

## 4. Kết quả thu thập tài liệu

### 4.1. Tổng hợp

| Chỉ số                                    |           Kết quả |
| ----------------------------------------- | ----------------: |
| Tổng số bài viết thu thập                 |         **5.483** |
| Bài viết tiếng Việt                       | **2.426 (44,2%)** |
| Thực thể xuất hiện trong kết quả thu thập |     **339 / 342** |
| Thực thể có ít nhất một bài tiếng Việt    |   **189 (55,8%)** |
| Thực thể không có bài tiếng Việt          |   **150 (44,2%)** |

### 4.2. Tỷ lệ bài viết tiếng Việt theo nhóm

| Nhóm thực thể                | Tổng số bài viết | Tỷ lệ bài viết tiếng Việt |
| ---------------------------- | ---------------: | ------------------------: |
| Sàn giao dịch                |               40 |                     97,5% |
| Bệnh lý                      |              188 |                     96,8% |
| Hãng hàng không              |              318 |                     96,5% |
| Sân bay                      |              547 |                     93,2% |
| Tổ chức phi chính phủ        |              210 |                     90,5% |
| Cơ quan chính phủ            |               58 |                     87,9% |
| Trường đại học               |              938 |                     87,8% |
| Tạp chí khoa học             |               46 |                     80,4% |
| Câu lạc bộ thể thao          |              316 |                     78,8% |
| Công ty niêm yết (đại chúng) |            1.605 |                      2,1% |
| Công ty nói chung            |              733 |                      0,4% |
| Tổ chức nói chung            |              484 |                      0,2% |
| **Tổng**                     |        **5.483** |                 **44,2%** |

### 4.3. Độ phủ bài tiếng Việt theo thực thể

| Nhóm thực thể                | Số bài tiếng Việt | Thực thể có bài tiếng Việt | Tổng số thực thể |
| ---------------------------- | ----------------: | -------------------------: | ---------------: |
| Trường đại học               |               824 |                         48 |               48 |
| Sân bay                      |               510 |                         28 |               28 |
| Hãng hàng không              |               307 |                         16 |               16 |
| Câu lạc bộ thể thao          |               249 |                         37 |               40 |
| Tổ chức phi chính phủ        |               190 |                         13 |               13 |
| Bệnh lý                      |               182 |                         10 |               10 |
| Cơ quan chính phủ            |                51 |                          6 |                6 |
| Sàn giao dịch                |                39 |                          2 |                2 |
| Tạp chí khoa học             |                37 |                          3 |                3 |
| Công ty niêm yết (đại chúng) |                33 |                         22 |              105 |
| Công ty nói chung            |                 3 |                          3 |               42 |
| Tổ chức nói chung            |                 1 |                          1 |               26 |
| **Tổng**                     |         **2.426** |                    **189** |          **339** |

### 4.4. Số bài tiếng Việt trên mỗi thực thể

![Histplot số lượng thực thể theo số bài tiếng Việt trên mỗi thực thể](so_thuc_the_theo_nhom_bai_tieng_viet.png)

![Histplot số bài tiếng Việt theo nhóm số bài trên mỗi thực thể](so_bai_tieng_viet_theo_nhom_thuc_the.png)

### 4.5. Kết quả tải và trích xuất nội dung trang

Kết quả tải nội dung của các URL tiếng Việt và ghi một bản ghi cho mỗi URL.

| Chỉ số                                 |               Kết quả |
| -------------------------------------- | --------------------: |
| Record/URL được xử lý                  |             **2.426** |
| Trang tải thành công                   |     **1.807 (74,5%)** |
| URL không thu thập được                |       **619 (25,5%)** |
| Thực thể có ít nhất một URL lỗi        |               **165** |
| Thực thể có ít nhất một URL thành công | **175 / 189 (92,6%)** |

<!-- Mỗi URL lỗi được ghi cùng thông tin thực thể và thông báo lỗi trong `data/brave_search_page_errors_vi.jsonl`; kết quả tải thành công và thất bại đều có record tương ứng trong `data/brave_search_page_text_vi.jsonl`. Các URL lỗi chưa được chạy lại. Tỷ lệ thành công/thất bại được tính trên **2.426 URL đã xử lý**. -->

---

## 5. Kết quả tên viết tắt và phạm vi dữ liệu ban đầu

- Có **125 thực thể** có ít nhất một tên viết tắt trong danh sách do LLM tạo ở bước 2, chiếm khoảng **66,1%** trong số **189 thực thể** có ít nhất một bài tiếng Việt.
- Trong nhóm này này, có **1.857 bài viết tiếng Việt**.
- Ở bước cuối, nội dung tài liệu sẽ được dùng để kiểm tra tên viết tắt. Các cặp được giữ lại tạo thành bộ dữ liệu **thực thể - tên viết tắt**.

---

## 6. Nhận xét chung

### Điểm tích cực

- Độ phủ theo thực thể cao: **125** thực thể trong kết quả có ít nhất một bài tiếng Việt và có tên viết tắt tiềm năng.
- Thu được nguồn dữ liệu web dồi dào, sẵn sàng kiểm tra tên viết tắt của các thực thể.

### Khó khăn

- Phân phối số bài không đồng đều: **99 / 339 thực thể (29,2%)** thuộc nhóm 15–19 bài đóng góp **1.755 / 2.426 (72,3%) bài tiếng Việt**. Tỷ lệ bài tiếng Việt thấp ở các nhóm **công ty nói chung (0,4%)** và **công ty niêm yết (2,1%)**.
- Thu thập dữ liệu còn phụ thuộc vào cơ chế bảo mật của trang web, không đảm bảo thu thập được toàn bộ nội dung của các URL.

---

## 7. Công việc tiếp theo

- Cải thiệm prompt ở **bước 2** để thu thập được nhiều tên viết tắt hơn và độ phủ cao hơn.
- Cải tiến câu truy vấn ở **bước 3** để thu thập nhiều tài liệu của các thực thể hơn.
- Hoàn thiện **bước 4** để thu thập nội dung và xác minh tên viết tắt trong tài liệu, tạo ra bộ dữ liệu gồm các cặp **(tên đầy đủ, tên viết tắt)** hoàn chỉnh.
