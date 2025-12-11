"""
Task Module Package
===================
Quản lý tất cả các chức năng liên quan đến Task trong hệ thống AI Assistant.

Modules:
- task_manager: CRUD operations cho tasks (PostgreSQL)
- task_notification_manager: Notification queue và delivery
- task_ui_manager: UI display functions (Chainlit)
- task_tools: Agent tools cho LLM

Usage:
    from task_module import task_manager as tm
    from task_module import task_notification_manager as tnm
    from task_module import task_ui_manager as tui
    from task_module import task_tools
"""

# Re-export các module chính
from . import task_manager
from . import task_notification_manager
from . import task_ui_manager
from . import task_tools

# Re-export các hằng số quan trọng
from .task_manager import (
    TASK_STATUS_PENDING,
    TASK_STATUS_PENDING_ACCEPTANCE,
    TASK_STATUS_IN_PROGRESS,
    TASK_STATUS_COMPLETED
)

__all__ = [
    'task_manager',
    'task_notification_manager', 
    'task_ui_manager',
    'task_tools',
    'TASK_STATUS_PENDING',
    'TASK_STATUS_PENDING_ACCEPTANCE',
    'TASK_STATUS_IN_PROGRESS',
    'TASK_STATUS_COMPLETED'
]

__version__ = '1.0.0'
