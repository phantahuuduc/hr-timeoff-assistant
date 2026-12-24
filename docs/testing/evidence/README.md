# Thư mục bằng chứng

- `eval_<bộ>_<mô hình>_<thời điểm>.json`: kết quả đánh giá AI do `tools/eval/run_eval.py` ghi (kèm tên mô hình và ngày chạy).
- `grades_golden_<thời điểm>.csv`: file cho hai người chấm độc lập bộ câu vàng.
- `E2E-01/` … `E2E-04/`: ảnh chụp màn hình (`NN_mô-tả.png`) và id đơn nghỉ.
- `odoo_test_<ngày>.log`: log lệnh chạy test mục 2.

Không commit kết quả `mock` (trường `backend` là `mock`); chúng chỉ để kiểm script.
