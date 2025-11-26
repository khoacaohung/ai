#!/bin/bash
# OSHIMA AI Management Script

case "$1" in
    start)
        echo "🚀 Starting OSHIMA AI services..."
        sudo systemctl start oshima-ai
        sudo systemctl start oshima-ai-api
        echo "✅ Services started"
        echo "📊 UI: https://ai.oshima.vn"
        echo "🔌 API: https://ai.oshima.vn/api"
        ;;
    stop)
        echo "🛑 Stopping OSHIMA AI services..."
        sudo systemctl stop oshima-ai
        sudo systemctl stop oshima-ai-api
        echo "✅ Services stopped"
        ;;
    restart)
        echo "🔄 Restarting OSHIMA AI services..."
        sudo systemctl restart oshima-ai
        sudo systemctl restart oshima-ai-api
        echo "✅ Services restarted"
        ;;
    status)
        echo "📊 OSHIMA AI Status:"
        echo ""
        echo "=== Chainlit UI ==="
        sudo systemctl status oshima-ai --no-pager -l
        echo ""
        echo "=== API Server ==="
        sudo systemctl status oshima-ai-api --no-pager -l
        ;;
    logs)
        echo "📄 OSHIMA AI Logs:"
        echo ""
        echo "=== Chainlit UI Logs (last 50 lines) ==="
        tail -50 /var/log/oshima-ai/app.log
        echo ""
        echo "=== API Server Logs (last 50 lines) ==="
        tail -50 /var/log/oshima-ai/api.log
        ;;
    enable)
        echo "⚙️ Enabling auto-start on boot..."
        sudo systemctl enable oshima-ai
        sudo systemctl enable oshima-ai-api
        echo "✅ Auto-start enabled"
        ;;
    disable)
        echo "⚙️ Disabling auto-start..."
        sudo systemctl disable oshima-ai
        sudo systemctl disable oshima-ai-api
        echo "✅ Auto-start disabled"
        ;;
    *)
        echo "OSHIMA AI Management Script"
        echo ""
        echo "Usage: $0 {start|stop|restart|status|logs|enable|disable}"
        echo ""
        echo "Commands:"
        echo "  start    - Start all services"
        echo "  stop     - Stop all services"
        echo "  restart  - Restart all services"
        echo "  status   - Show service status"
        echo "  logs     - Show recent logs"
        echo "  enable   - Enable auto-start on boot"
        echo "  disable  - Disable auto-start"
        exit 1
        ;;
esac
