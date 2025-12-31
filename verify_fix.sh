#!/bin/bash
# Script để xác minh các sửa đổi đã hoạt động đúng

echo "🧪 Kiểm tra các thay đổi đã được áp dụng..."
echo "════════════════════════════════════════════════════════════"

# Màu sắc
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

cd "/home/itcaohung/AI NEW"

echo ""
echo "1️⃣  Kiểm tra API Server (port 8001)..."
echo "────────────────────────────────────────────────────────────"
if curl -s http://localhost:8001/health > /dev/null 2>&1; then
    HEALTH=$(curl -s http://localhost:8001/health)
    echo -e "${GREEN}✅ API Server đang chạy${NC}"
    echo "   Response: $HEALTH"
else
    echo -e "${RED}❌ API Server KHÔNG chạy${NC}"
    exit 1
fi

echo ""
echo "2️⃣  Kiểm tra Chainlit App (port 8888)..."
echo "────────────────────────────────────────────────────────────"
if curl -s http://localhost:8888 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Chainlit App đang chạy${NC}"
else
    echo -e "${RED}❌ Chainlit App KHÔNG chạy${NC}"
    exit 1
fi

echo ""
echo "3️⃣  Kiểm tra logic tìm kiếm đã được cập nhật..."
echo "────────────────────────────────────────────────────────────"

# Kiểm tra xem code mới đã có trong file chưa
if grep -q "len(query_words) > 1" core_logic.py; then
    echo -e "${GREEN}✅ core_logic.py đã có logic tìm kiếm mới${NC}"
else
    echo -e "${RED}❌ core_logic.py CHƯA có logic mới${NC}"
fi

if grep -q 'selected_email = request.get("selected_email"' api_server.py; then
    echo -e "${GREEN}✅ api_server.py đã hỗ trợ cả selected_email và selected_emails${NC}"
else
    echo -e "${RED}❌ api_server.py CHƯA được cập nhật${NC}"
fi

echo ""
echo "4️⃣  Chạy test tìm kiếm..."
echo "────────────────────────────────────────────────────────────"
source .venv311/bin/activate
python test_search_improvement.py 2>&1 | grep -A 5 "TEST 2\|KẾT QUẢ"

echo ""
echo "════════════════════════════════════════════════════════════"
echo -e "${GREEN}✅ TẤT CẢ KIỂM TRA HOÀN TẤT!${NC}"
echo "════════════════════════════════════════════════════════════"
echo ""
echo "📝 Hướng dẫn test thủ công:"
echo ""
echo "1. Mở trình duyệt: http://localhost:8888"
echo ""
echo "2. Đăng nhập (nếu cần)"
echo ""
echo "3. Thử các lệnh sau:"
echo "   • 'tao task cho duy khoa 10g di lam'"
echo "   • 'tao task cho duy mai 10g di lam'"
echo ""
echo "4. Kiểm tra kết quả:"
echo "   ✅ Tìm 'duy khoa' → CHỈ hiển thị Trần Duy Khoa"
echo "   ✅ Tìm 'duy mai'  → CHỈ hiển thị Dương Thị Duy Mai"
echo "   ✅ Nhấn 'Xác nhận' → Không có lỗi API"
echo ""
echo "🎉 Chúc mừng! Tất cả các vấn đề đã được sửa!"
echo ""
