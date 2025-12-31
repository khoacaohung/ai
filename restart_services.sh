#!/bin/bash
# Script để restart API server và Chainlit app một cách an toàn

echo "🔄 Bắt đầu restart services..."

# Màu sắc
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Thư mục gốc
cd "/home/itcaohung/AI NEW"

# Kích hoạt virtual environment
source .venv311/bin/activate

echo ""
echo "📡 Bước 1: Restart API Server (port 8001)..."
echo "────────────────────────────────────────────"

# Tìm và kill API server cũ
API_PIDS=$(ps aux | grep "python.*api_server.py" | grep -v grep | awk '{print $2}')

if [ -n "$API_PIDS" ]; then
    echo -e "${YELLOW}⏸️  Dừng API server cũ...${NC}"
    for PID in $API_PIDS; do
        echo "   Killing PID: $PID"
        kill -15 $PID  # SIGTERM (graceful shutdown)
    done
    sleep 2
    
    # Kiểm tra nếu vẫn còn chạy thì kill -9
    API_PIDS=$(ps aux | grep "python.*api_server.py" | grep -v grep | awk '{print $2}')
    if [ -n "$API_PIDS" ]; then
        echo -e "${RED}⚠️  Force kill API server...${NC}"
        for PID in $API_PIDS; do
            kill -9 $PID
        done
    fi
else
    echo -e "${YELLOW}ℹ️  API server không chạy${NC}"
fi

# Khởi động lại API server
echo -e "${GREEN}🚀 Khởi động API server mới...${NC}"
nohup python api_server.py > /tmp/api_server.log 2>&1 &
API_PID=$!
echo "   PID mới: $API_PID"

# Đợi API server khởi động
sleep 3

# Kiểm tra API server
if curl -s http://localhost:8001/health > /dev/null 2>&1; then
    echo -e "${GREEN}✅ API Server đã khởi động thành công!${NC}"
else
    echo -e "${RED}❌ Lỗi: API Server không khởi động được${NC}"
    echo "   Xem log tại: /tmp/api_server.log"
    exit 1
fi

echo ""
echo "🌐 Bước 2: Restart Chainlit App (port 8888)..."
echo "────────────────────────────────────────────"

# Tìm và kill Chainlit cũ (port 8888)
CHAINLIT_PIDS=$(ps aux | grep "chainlit run app.py" | grep "8888" | grep -v grep | awk '{print $2}')

if [ -n "$CHAINLIT_PIDS" ]; then
    echo -e "${YELLOW}⏸️  Dừng Chainlit cũ...${NC}"
    for PID in $CHAINLIT_PIDS; do
        echo "   Killing PID: $PID"
        kill -15 $PID
    done
    sleep 3
    
    # Force kill nếu cần
    CHAINLIT_PIDS=$(ps aux | grep "chainlit run app.py" | grep "8888" | grep -v grep | awk '{print $2}')
    if [ -n "$CHAINLIT_PIDS" ]; then
        echo -e "${RED}⚠️  Force kill Chainlit...${NC}"
        for PID in $CHAINLIT_PIDS; do
            kill -9 $PID
        done
    fi
else
    echo -e "${YELLOW}ℹ️  Chainlit không chạy${NC}"
fi

# Khởi động lại Chainlit
echo -e "${GREEN}🚀 Khởi động Chainlit mới...${NC}"
nohup chainlit run app.py --host 0.0.0.0 --port 8888 > /tmp/chainlit_app.log 2>&1 &
CHAINLIT_PID=$!
echo "   PID mới: $CHAINLIT_PID"

# Đợi Chainlit khởi động
sleep 5

# Kiểm tra Chainlit
if curl -s http://localhost:8888 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Chainlit đã khởi động thành công!${NC}"
else
    echo -e "${RED}❌ Lỗi: Chainlit không khởi động được${NC}"
    echo "   Xem log tại: /tmp/chainlit_app.log"
    exit 1
fi

echo ""
echo "════════════════════════════════════════════"
echo -e "${GREEN}✅ HOÀN THÀNH! Tất cả services đã restart${NC}"
echo "════════════════════════════════════════════"
echo ""
echo "📊 Trạng thái:"
echo "   • API Server:  http://localhost:8001 (PID: $API_PID)"
echo "   • Chainlit UI: http://localhost:8888 (PID: $CHAINLIT_PID)"
echo ""
echo "📝 Logs:"
echo "   • API Server:  tail -f /tmp/api_server.log"
echo "   • Chainlit:    tail -f /tmp/chainlit_app.log"
echo ""
echo "🧪 Test ngay:"
echo "   1. Mở trình duyệt: http://localhost:8888"
echo "   2. Thử tạo task: 'tao task cho duy khoa va duy mai 10g di lam'"
echo "   3. Kiểm tra kết quả tìm kiếm - chỉ hiển thị đúng người"
echo ""
