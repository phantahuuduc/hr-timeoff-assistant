# Ảnh Odoo của dự án: Odoo 19.0 chính thức + thư viện module cần.
# requirements.txt của Odoo 19 không có các gói dưới đây (docs/research/Odoo_Technical_Research.md, mục 7).
# Chưa dựng thử bằng Docker — xem POC-15 trong docs/research/Feasibility_POC.md.
FROM odoo:19.0

USER root
RUN pip3 install --no-cache-dir --break-system-packages \
        chromadb-client==1.5.9 \
        python-docx==1.2.0 \
        openai==3.66.0 \
        anthropic==2.19.0
USER odoo
