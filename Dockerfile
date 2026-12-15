# Ảnh Odoo của dự án: Odoo 19.0 chính thức + thư viện module cần.
# requirements.txt của Odoo 19 không có các gói dưới đây (docs/research/Odoo_Technical_Research.md, mục 7).
# Đã dựng thử bằng Docker ngày 15/12/2026 — xem POC-15 trong docs/research/Feasibility_POC.md.
FROM odoo:19.0

USER root
# --ignore-installed: typing_extensions do Debian cài sẵn, pip không gỡ được (RECORD file not found).
RUN pip3 install --no-cache-dir --break-system-packages --ignore-installed typing_extensions \
        chromadb-client==1.5.9 \
        python-docx==1.2.0 \
        openai==3.66.0 \
        anthropic==2.19.0
USER odoo
