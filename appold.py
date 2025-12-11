# app.py
# (PHIÃŠN Báº¢N HOÃ€N CHá»ˆNH - ÄÃ GỘP VÀ SỬA LỖI)

import os
import re
import json
import uuid
import base64
import html
import shutil
import sqlite3 # <-- MỚI: Cho CSDL User
import traceback
import logging
from collections import defaultdict
from werkzeug.security import generate_password_hash, check_password_hash # <-- MỚI: Băm mật khẩu
import pandas as pd
import docx # từ python-docx
import pypdf
import unidecode
from langchain_text_splitters import RecursiveCharacterTextSplitter
# from langchain_chroma import Chroma  # Removed - using PostgreSQL pgvector only
from langchain_postgres.vectorstores import PGVector
from bge_embeddings import get_bge_embeddings  # BGE-M3 thay thế OpenAI
# from langchain_huggingface import HuggingFaceEmbeddings  # âš ï¸ DISABLED: PyTorch conflict
from langchain_core.prompts import PromptTemplate
from postgres_utils import get_postgres_connection_string, init_connection_pool, test_connection
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI
from bs4 import BeautifulSoup
# from chromadb.config import Settings  # Removed - using PostgreSQL only
import contextvars
from datetime import datetime, timedelta # <-- SỬA: Thêm timedelta
from typing import List, Tuple, Optional, Union, Dict, Any
from pydantic import BaseModel, Field 
import chainlit as cl
from chainlit import Image as ClImage
from chainlit import Video as ClVideo, Text as ClText
from chainlit import File as ClFile
from chainlit.types import ThreadDict  # 🔥 V108: Import ThreadDict
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from apscheduler.triggers.interval import IntervalTrigger
from langchain.tools import tool
import requests
from langchain.agents import AgentExecutor
from langchain.agents import create_openai_tools_agent
from dateutil import parser as dtparser  # pip install python-dateutil
from apscheduler.schedulers.asyncio import AsyncIOScheduler  # pip install apscheduler
from apscheduler.triggers.date import DateTrigger
import pytz  # pip install pytz
import asyncio
from docx import Document
import note_manager  # Module quản lý ghi chú (không dùng cl)
import file_manager  # Module quản lý file (không dùng cl)
import reminder_manager as rm  # Module quản lý reminders
import firebase_admin
from firebase_admin import credentials, messaging
from asyncio import Queue
from apscheduler.triggers.date import DateTrigger
import calendar
from typing import Any
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.cron import CronTrigger # <--- MỚI: Thêm CronTrigger
from chainlit.element import CustomElement # <-- 🚀 THÊM DÒNG NÀY
# --- MỚI: Thêm các import bị thiếu cho RAG/Agent ---
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from core_logic import decode_utf8_safe  # 🔧 Fix font tiếng Việt khi dùng embedding
# ----------------------------------------------------
import io
import sys
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except Exception as e:
        # Xử lý nếu việc thay đổi encoding không thành công (rất hiếm)
        print(f"Lỗi khi cấu hình UTF-8: {e}", file=sys.stderr)
GLOBAL_MESSAGE_QUEUE: Optional[Queue] = None   # "Tá»•ng Ä‘Ã i" (chá»‰ 1)
ACTIVE_SESSION_QUEUES = {}                     # (Sá»¬A) { user_id_str: [queue1, queue2] }
POLLER_STARTED = False                         # Cá» Ä‘á»ƒ khá»Ÿi Ä‘á»™ng Tá»•ng Ä‘Ã i (1 láº§n)
NOTIFICATION_POLLER_STARTED = False            # Cá» Ä‘á»ƒ khá»Ÿi Ä‘á»™ng Task Notification Poller (1 láº§n)
PENDING_BROADCASTS = []  # LÆ°u tin nháº¯n tá»•ng Ä‘Ã i khi chÆ°a cÃ³ event loop/broadcaster

# âœ… FIX: Khá»Ÿi táº¡o GLOBAL_MESSAGE_QUEUE ngay khi module load
# Äáº£m báº£o scheduler jobs cÃ³ thá»ƒ access queue khi cháº¡y
_MAIN_EVENT_LOOP = None  # Store main event loop for scheduler thread access

def _init_global_queue():
    """Khá»Ÿi táº¡o GLOBAL_MESSAGE_QUEUE vÃ  broadcaster poller ngay khi app start"""
    global GLOBAL_MESSAGE_QUEUE, POLLER_STARTED, _MAIN_EVENT_LOOP
    if GLOBAL_MESSAGE_QUEUE is None:
        try:
            # Láº¥y event loop hiá»‡n táº¡i hoáº·c táº¡o má»›i náº¿u chÆ°a cÃ³
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Store loop globally for scheduler threads
            _MAIN_EVENT_LOOP = loop
            
            GLOBAL_MESSAGE_QUEUE = asyncio.Queue()
            print("âœ… [Global Init] GLOBAL_MESSAGE_QUEUE Ä‘Ã£ Ä‘Æ°á»£c khá»Ÿi táº¡o")
            
            # Khá»Ÿi Ä‘á»™ng broadcaster poller
            if not POLLER_STARTED:
                asyncio.create_task(global_broadcaster_poller())
                POLLER_STARTED = True
                print("âœ… [Global Init] Global Broadcaster Poller Ä‘Ã£ khá»Ÿi Ä‘á»™ng")
        except Exception as e:
            print(f"âŒ [Global Init] Lá»—i khá»Ÿi táº¡o GLOBAL_MESSAGE_QUEUE: {e}")                      # Cá» Ä‘á»ƒ khá»Ÿi Ä‘á»™ng Tá»•ng Ä‘Ã i (1 láº§n)
# =========================================================
# ðŸ“¦ Env
# =========================================================
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
# Push-noti config (cÃ³ thá»ƒ Ä‘Æ°a vÃ o .env)
PUSH_API_URL = "https://ocrm.oshima.vn/api/method/createpushnoti"
PUSH_API_TOKEN = os.getenv("OCRMPUSH_TOKEN", "1773d804508a47b:d3ca2affa83ccab")
PUSH_DEFAULT_URL = "https://ocrm.oshima.vn/app/server-script/tao%20pushnoti"
# (Ngay dÆ°á»›i SEARCH_API_URL)
SEARCH_API_URL = "https://ocrm.oshima.vn/api/method/searchlistproductnew" # <-- DÃ²ng Ä‘Ã£ cÃ³
DETAIL_API_URL = "https://ocrm.oshima.vn/api/method/getproductdetail" # <-- ðŸš€ THÃŠM DÃ’NG NÃ€Y
# NEW: chá»n cÃ¡ch gá»­i body: "data" (raw JSON string) hoáº·c "json" (requests.json)
PUSH_SEND_MODE = "form"

# NEW: verify SSL (Ä‘áº·t 0 náº¿u mÃ¡y cÃ³ chá»©ng chá»‰ ná»™i bá»™)
PUSH_VERIFY_TLS = os.getenv("PUSH_VERIFY_TLS", "true").strip().lower() not in ("0", "false", "no")

# (Tuá»³ chá»n) In cáº¥u hÃ¬nh khi khá»Ÿi Ä‘á»™ng Ä‘á»ƒ debug
print(f"[PUSH] url={PUSH_API_URL} verify_tls={PUSH_VERIFY_TLS} token_head={PUSH_API_TOKEN[:6]}***")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Cáº¤U TRÃšC ÄÆ¯á»œNG DáºªN ---
SEARCH_API_URL = "https://ocrm.oshima.vn/api/method/searchlistproductnew"
GETUSER_API_URL = os.getenv("GETUSER_API_URL", "https://ocrm.oshima.vn/api/method/getuserocrm")
CHART_API_URL = "https://ocrm.oshima.vn/api/method/salesperson" # <-- Khai bÃ¡o tháº³ng URL á»Ÿ Ä‘Ã¢y
CHANGEPASS_API_URL="https://ocrm.oshima.vn/api/method/changepassword"
# 2. ThÆ° má»¥c toÃ n cá»¥c cho file public (khÃ´ng Ä‘á»•i)
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
# ThÆ° má»¥c nÃ y sáº½ chá»©a file upload cá»§a *táº¥t cáº£* user
# ChÃºng ta sáº½ phÃ¢n tÃ¡ch báº±ng tÃªn file (uuid)
PUBLIC_FILES_DIR = os.path.join(PUBLIC_DIR, "files")
os.makedirs(PUBLIC_FILES_DIR, exist_ok=True)

# 3. ThÆ° má»¥c Má»šI chá»©a Táº¤T Cáº¢ dá»¯ liá»‡u riÃªng cá»§a ngÆ°á»i dÃ¹ng
USER_DATA_ROOT = os.path.join(BASE_DIR, "user_data")
os.makedirs(USER_DATA_ROOT, exist_ok=True)



# 5. CÃ¡c thÆ° má»¥c con (SESSIONS, VECTOR) sáº½ Ä‘Æ°á»£c táº¡o Ä‘á»™ng theo user_id
# (ThÃªm vÃ o khoáº£ng dÃ²ng 100)

# --- ðŸš€ THÃŠM DÃ’NG NÃ€Y (Theo cÃ¡ch cá»§a báº¡n) ðŸš€ ---

# --- ðŸš€ Káº¾T THÃšC THÃŠM DÃ’NG ðŸš€ ---

CHANGEPASS_API_URL = os.getenv("CHANGEPASS_API_URL", "")

# ThÆ° má»¥c sessions vÃ  CSDL
USER_SESSIONS_ROOT = os.path.join(USER_DATA_ROOT, "sessions")
os.makedirs(USER_SESSIONS_ROOT, exist_ok=True)

USERS_DB_FILE = os.path.join(USER_DATA_ROOT, "users.sqlite")

# Vector DB Táº¬P TRUNG (1 DB duy nháº¥t cho táº¥t cáº£ user)
SHARED_VECTOR_DB_DIR = os.path.join(USER_DATA_ROOT, "shared_vector_db")
os.makedirs(SHARED_VECTOR_DB_DIR, exist_ok=True)

# Fact Dict váº«n tÃ¡ch riÃªng
USER_FACT_DICTS_ROOT = os.path.join(USER_DATA_ROOT, "fact_dictionaries")
os.makedirs(USER_FACT_DICTS_ROOT, exist_ok=True)

# Giá»¯ ID user Ä‘á»“ng nháº¥t (lowercase, bá» khoáº£ng tráº¯ng thá»«a)
def _normalize_user_id(user_id: Optional[str]) -> str:
    return (user_id or "").strip().lower()

# --- Pending message storage (offline queue) ---
_PENDING_MESSAGE_TABLE_READY = False


def _ensure_pending_message_table():
    """Äáº£m báº£o báº£ng pending_messages tá»“n táº¡i trong SQLite."""
    global _PENDING_MESSAGE_TABLE_READY
    if _PENDING_MESSAGE_TABLE_READY:
        return

    try:
        conn = sqlite3.connect(USERS_DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                sent INTEGER DEFAULT 0,
                sent_at DATETIME
            )
            """
        )
        conn.commit()
        conn.close()
        _PENDING_MESSAGE_TABLE_READY = True
        print("âœ… [OfflineQueue] pending_messages table ready")
    except Exception as e:
        print(f"âŒ [OfflineQueue] Failed to init table: {e}")


def _store_pending_message_sync(user_email: str, payload: Dict[str, Any]):
    """LÆ°u tin nháº¯n khi user offline (cháº¡y trong thread)."""
    if not user_email or not payload:
        return

    _ensure_pending_message_table()
    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO pending_messages (user_email, payload) VALUES (?, ?)",
            (user_email.lower(), json.dumps(payload, ensure_ascii=False))
        )
        conn.commit()
        print(f"ðŸ—ƒï¸ [OfflineQueue] Stored pending message for {user_email}")
    except Exception as e:
        print(f"âŒ [OfflineQueue] Error storing message: {e}")
    finally:
        conn.close()


def _fetch_pending_messages_sync(user_email: str) -> List[Dict[str, Any]]:
    """Láº¥y danh sÃ¡ch tin nháº¯n offline chÆ°a gá»­i."""
    if not user_email:
        return []

    _ensure_pending_message_table()
    conn = sqlite3.connect(USERS_DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, payload, created_at FROM pending_messages
            WHERE user_email = ? AND sent = 0
            ORDER BY created_at ASC
            LIMIT 200
            """,
            (user_email.lower(),)
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows] if rows else []
    except Exception as e:
        print(f"âŒ [OfflineQueue] Error fetching messages: {e}")
        return []
    finally:
        conn.close()


def _mark_pending_messages_sent_sync(message_ids: List[int]):
    """ÄÃ¡nh dáº¥u cÃ¡c tin nháº¯n offline Ä‘Ã£ gá»­i."""
    if not message_ids:
        return

    _ensure_pending_message_table()
    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        placeholder = ",".join(["?"] * len(message_ids))
        cursor.execute(
            f"UPDATE pending_messages SET sent = 1, sent_at = CURRENT_TIMESTAMP WHERE id IN ({placeholder})",
            message_ids
        )
        conn.commit()
        print(f"âœ… [OfflineQueue] Marked {len(message_ids)} pending messages as sent")
    except Exception as e:
        print(f"âŒ [OfflineQueue] Error marking messages: {e}")
    finally:
        conn.close()


async def store_pending_message(user_email: str, payload: Dict[str, Any]) -> None:
    """Async wrapper lÆ°u tin nháº¯n offline."""
    await asyncio.to_thread(_store_pending_message_sync, user_email, payload)


async def deliver_pending_messages(user_email: str) -> int:
    """Gá»­i cÃ¡c tin nháº¯n offline cho user khi há» Ä‘Äƒng nháº­p láº¡i."""
    user_key = (user_email or "").lower()
    if not user_key:
        return 0

    records = await asyncio.to_thread(_fetch_pending_messages_sync, user_key)
    if not records:
        return 0

    queues = ACTIVE_SESSION_QUEUES.get(user_key, [])
    if not queues:
        return 0

    delivered_ids: List[int] = []
    delivered_count = 0

    for record in records:
        payload_raw = record.get("payload")
        if not payload_raw:
            continue

        try:
            msg_data = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
        except Exception as e:
            print(f"âŒ [OfflineQueue] Invalid payload JSON: {e}")
            continue

        sent_to_any = False
        for queue in list(queues):
            try:
                await queue.put(msg_data)
                sent_to_any = True
            except Exception as e:
                print(f"âŒ [OfflineQueue] Error delivering message: {e}")

        if sent_to_any:
            record_id = record.get("id")
            if record_id is not None:
                delivered_ids.append(record_id)
            delivered_count += 1

    if delivered_ids:
        await asyncio.to_thread(_mark_pending_messages_sent_sync, delivered_ids)

    if delivered_count:
        print(f"ðŸ“¬ [OfflineQueue] Delivered {delivered_count} pending messages to {user_key}")

    return delivered_count


def _fetch_pending_task_notifications_sync(user_email: str) -> List[Dict[str, Any]]:
    if not user_email:
        return []

    conn = sqlite3.connect(USERS_DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_email, task_id, task_title, task_description, notification_type, created_at
            FROM notification_queue
            WHERE sent = 0 AND LOWER(user_email) = ?
            ORDER BY created_at ASC
            LIMIT 200
            """,
            (user_email.lower(),)
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows] if rows else []
    except Exception as e:
        print(f"âŒ [Task Notification] Error fetching pending rows: {e}")
        return []
    finally:
        conn.close()


def _mark_notifications_sent_sync(notification_ids: List[int]):
    if not notification_ids:
        return

    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        placeholders = ",".join(["?"] * len(notification_ids))
        cursor.execute(
            f"UPDATE notification_queue SET sent = 1 WHERE id IN ({placeholders})",
            notification_ids
        )
        conn.commit()
    except Exception as e:
        print(f"âŒ [Task Notification] Error marking sent: {e}")
    finally:
        conn.close()


def _mark_notifications_sent_by_task_sync(user_email: str, task_id: int):
    if not user_email or task_id is None:
        return

    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE notification_queue SET sent = 1 WHERE LOWER(user_email) = ? AND task_id = ?",
            (user_email.lower(), task_id)
        )
        conn.commit()
    except Exception as e:
        print(f"âŒ [Task Notification] Error marking sent by task: {e}")
    finally:
        conn.close()

async def _dispatch_task_notification(notif: Dict[str, Any], queues_for_user: List[asyncio.Queue]) -> str:
    """Gá»­i 1 báº£n ghi notification cho táº¥t cáº£ queue cá»§a user.

    Returns:
        "sent" náº¿u Ä‘Ã£ gá»­i thÃ nh cÃ´ng,
        "acked" náº¿u task Ä‘Ã£ Ä‘Æ°á»£c xÃ¡c nháº­n vÃ  khÃ´ng cáº§n gá»­i,
        "queued" náº¿u user offline (khÃ´ng cÃ³ queue),
        "failed" náº¿u gá»­i tháº¥t báº¡i.
    """

    if not notif:
        return "failed"

    user_email = (notif.get("user_email") or "").lower()
    task_id = notif.get("task_id")

    if not user_email or task_id is None:
        return "failed"

    ack_key = f"{user_email}:{task_id}"
    if TASK_ACK_STATUS.get(ack_key):
        print(f"â­ï¸ [Task Notification] Task #{task_id} already acked by {user_email}")
        return "acked"

    if not queues_for_user:
        return "queued"

    notification_type = notif.get("notification_type")
    task_title = notif.get("task_title")
    task_description = notif.get("task_description")
    created_at = notif.get("created_at")

    actions = None
    if notification_type == "REMIND":
        icon = "â°ðŸ””"
        title_text = "ÄÃƒ Äáº¾N GIá»œ"
        content = f"{icon} **{title_text}: {task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += f"â° _Thá»i gian: {created_at}_"
    elif notification_type == "REPEAT":
        icon = "â°ðŸ”"
        title_text = "ÄÃƒ Äáº¾N GIá»œ (Láº·p láº¡i)"
        content = f"{icon} **{title_text}: {task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += f"â° _Thá»i gian: {created_at}_"
    elif notification_type == "ASSIGNED":
        icon = "ðŸ“‹ðŸ‘¤"
        content = f"{icon} **Báº¡n Ä‘Æ°á»£c giao cÃ´ng viá»‡c má»›i**\n\n"
        content += f"ðŸ“‹ **{task_title}**\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += "âœ… _Vui lÃ²ng xÃ¡c nháº­n nháº­n task_"
        actions = [
            {
                "name": "ack_task",
                "label": "âœ… XÃ¡c nháº­n nháº­n task",
                "payload": {"action": "acknowledge_task", "task_id": task_id}
            }
        ]
    else:
        icon = "ðŸ“¬"
        content = f"{icon} **{task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_"

    msg_data = {
        "target_user_id": user_email,
        "author": "Há»‡ thá»‘ng",
        "content": content,
        "actions": actions
    }

    sent_any = False
    for queue in list(queues_for_user):
        try:
            await queue.put(msg_data)
            sent_any = True
        except Exception as e:
            print(f"âŒ [Task Notification] Error sending to queue: {e}")

    if sent_any:
        print(f"âœ… [Task Notification] Sent notification for task #{task_id} to {user_email}")
        return "sent"

    return "failed"


async def deliver_pending_task_notifications(user_email: str) -> int:
    """Gá»­i láº¡i thÃ´ng bÃ¡o task khi user Ä‘Äƒng nháº­p, trÃ¡nh spam nhiá»u báº£n ghi."""
    user_key = (user_email or "").lower()
    if not user_key:
        return 0

    pending = await asyncio.to_thread(_fetch_pending_task_notifications_sync, user_key)
    if not pending:
        return 0

    queues = ACTIVE_SESSION_QUEUES.get(user_key, [])
    if not queues:
        return 0

    # Gom theo task vÃ  chá»‰ giá»¯ thÃ´ng bÃ¡o má»›i nháº¥t Ä‘á»ƒ trÃ¡nh gá»­i trÃ¹ng láº·p
    grouped: Dict[Any, List[Dict[str, Any]]] = {}
    for notif in pending:
        task_id = notif.get("task_id")
        if task_id is None:
            key = ("__generic__", notif.get("id"))
        else:
            key = task_id
        grouped.setdefault(key, []).append(notif)

    selected: List[Dict[str, Any]] = []
    suppress_ids: List[int] = []

    for key, items in grouped.items():
        items.sort(key=lambda n: n.get("created_at") or "", reverse=True)
        selected.append(items[0])
        for extra in items[1:]:
            extra_id = extra.get("id")
            if extra_id is not None:
                suppress_ids.append(extra_id)

    # Sáº¯p xáº¿p láº¡i theo thá»i gian Ä‘á»ƒ user xem dá»… hÆ¡n
    selected.sort(key=lambda n: n.get("created_at") or "")

    sent_ids: List[int] = []
    delivered = 0

    for notif in selected:
        status = await _dispatch_task_notification(notif, queues)
        if status in ("sent", "acked"):
            notif_id = notif.get("id")
            if notif_id is not None:
                sent_ids.append(notif_id)
            delivered += 1

    ids_to_mark = sent_ids + suppress_ids
    if ids_to_mark:
        await asyncio.to_thread(_mark_notifications_sent_sync, ids_to_mark)

    if delivered:
        print(f"ðŸ“¬ [Task Notification] Delivered {delivered} queued notifications to {user_key} (deduped)")

    if suppress_ids:
        print(f"ðŸ§¹ [Task Notification] Suppressed {len(suppress_ids)} duplicate pending rows for {user_key}")

    return delivered


# NEW: timeout giÃ¢y
PUSH_TIMEOUT = int(os.getenv("PUSH_TIMEOUT", "15"))

# Timezone VN
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# Cache vectorstore toÃ n cá»¥c (chá»‰ khá»Ÿi táº¡o 1 láº§n) - Migrated to PostgreSQL
_SHARED_VECTORSTORE_CL = None
_PGVECTOR_COLLECTION_NAME = "shared_memory"
_PGVECTOR_TABLE_NAME = "langchain_pg_embedding"
# Global Scheduler (khá»Ÿi táº¡o 1 láº§n)
SCHEDULER: Optional[AsyncIOScheduler] = None

# Import scheduler jobs tá»« module riÃªng (trÃ¡nh lá»—i Windows path trong APScheduler)
# Inject callbacks Ä‘á»ƒ trÃ¡nh circular import
import scheduler_jobs
from scheduler_jobs import _do_push, _sync_users_from_api_sync, _first_fire_escalation_job, _push_task_notification, _tick_job_sync

# Cáº¥u hÃ¬nh nÆ¡i lÆ°u trá»¯ job (database) - MIGRATED TO PostgreSQL
from postgres_utils import get_postgres_connection_string
from apscheduler.jobstores.memory import MemoryJobStore
jobstores = {
    'default': SQLAlchemyJobStore(url=get_postgres_connection_string()),
    'memory': MemoryJobStore()  # Cho cÃ¡c job khÃ´ng cáº§n persist (sync_users_job)
}
print("âœ… [APScheduler] Sá»­ dá»¥ng PostgreSQL jobstore")

# Theo dÃµi cÃ¡c â€œescalating remindersâ€ Ä‘ang cháº¡y theo tá»«ng session
ACTIVE_ESCALATIONS = {}  # { internal_session_id: { "repeat_job_id": str, "acked": bool } }

# Theo dÃµi task notifications Ä‘Ã£ Ä‘Æ°á»£c acknowledge (Ä‘á»ƒ ngá»«ng nháº¯c láº¡i)
TASK_ACK_STATUS = {}  # { "user_email:task_id": True/False }

# =========================================================
#  V108: DATA LAYER - CHAT HISTORY (MIGRATED TO PostgreSQL)
# =========================================================
try:
    from data_layer_postgres import PostgreSQLDataLayer
    cl_data_layer = PostgreSQLDataLayer()
    print("âœ… [DataLayer] Sá»­ dá»¥ng PostgreSQL")
except Exception as e:
    print(f"âš ï¸ [DataLayer] Lá»—i káº¿t ná»‘i PostgreSQL: {e}. Fallback sang SQLite...")
    from data_layer import SQLiteDataLayer
    cl_data_layer = SQLiteDataLayer(db_path="memory_db/chainlit_history.db")
    print("âœ… [DataLayer] Sá»­ dá»¥ng SQLite (Fallback)")

# =========================================================
# ðŸ” Má»šI: Quáº£n lÃ½ CSDL User (SQLite + Werkzeug)
# =========================================================
# (DÃ¡n vÃ o khoáº£ng dÃ²ng 130)

# --- ðŸš€ Báº®T Äáº¦U: Cáº¤U HÃŒNH AVATAR HELPER (V47) ðŸš€ ---

def _sanitize_email_for_path(email: str) -> str:
    """
    (Má»šI - GIá»NG NICEGUI)
    Chuyá»ƒn email thÃ nh tÃªn thÆ° má»¥c an toÃ n.
    VÃ­ dá»¥: "user@domain.com" -> "user_domain_com"
    """
    # Thay @ vÃ  . báº±ng _
    safe_name = re.sub(r"[@\.]", "_", email)
    # XÃ³a cÃ¡c kÃ½ tá»± khÃ´ng an toÃ n cÃ²n láº¡i
    safe_name = re.sub(r"[^a-zA-Z0-9_\-]", "", safe_name)
    return safe_name.lower()  # Lowercase Ä‘á»ƒ trÃ¡nh phÃ¢n biá»‡t chá»¯ hoa/thÆ°á»ng


def get_user_fact_dict_path(user_email: str) -> str:
    """
    (Má»šI - GIá»NG NICEGUI)
    Láº¥y Ä‘Æ°á»ng dáº«n file JSON tá»« Ä‘iá»ƒn fact cá»§a user.
    DÃ¹ng EMAIL lÃ m Ä‘á»‹nh danh.
    """
    safe_name = _sanitize_email_for_path(user_email)
    user_dir = os.path.join(USER_FACT_DICTS_ROOT, safe_name)
    os.makedirs(user_dir, exist_ok=True)
    return os.path.join(user_dir, "fact_map.json")
# ==================== PATCH 3: Tá»I Æ¯U HÃ“A Tá»C Äá»˜ TÃŒM KIáº¾M ====================
# ThÃªm vÃ o Ä‘áº§u file (sau cÃ¡c import, khoáº£ng dÃ²ng 50)

# Cache collection Ä‘á»ƒ trÃ¡nh gá»i .get() nhiá»u láº§n
_FILE_LIST_CACHE = {}
_CACHE_TIMEOUT = 5  # seconds

# ðŸš€ CACHE CHO GPT CLASSIFY (TrÃ¡nh gá»i GPT nhiá»u láº§n vá»›i cÃ¹ng query)
_CLASSIFY_CACHE = {}  # { "query_hash": (fact_key, fact_label, core_query) }
_CLASSIFY_CACHE_TIMEOUT = 300  # 5 phÃºt

# =========================================================
# ðŸ” HELPER: TÃŒM KIáº¾M USER THEO TÃŠN
# =========================================================

async def search_users_by_name(name_query: str) -> List[Dict]:
    """TÃ¬m user theo tÃªn/email, Æ°u tiÃªn khá»›p gáº§n Ä‘Ãºng cÃ³ bá» dáº¥u."""
    search_term = (name_query or "").strip()
    print(f"ðŸ” [search_users_by_name] TÃ¬m kiáº¿m: '{search_term}'")
    
    if not search_term:
        return []

    query_norm = unidecode.unidecode(search_term).lower()
    collected: List[Dict[str, Any]] = []

    # --- 1) Thá»­ Postgres báº£ng app_users ---
    try:
        from user_auth_postgres import execute_query as pg_execute_query

        sql = """
            SELECT email, name, is_admin, is_active
            FROM app_users
            WHERE is_active = 1
            ORDER BY name
            LIMIT 200
        """

        rows = await asyncio.to_thread(pg_execute_query, sql, fetch=True)
        if rows:
            collected.extend(dict(row) for row in rows)
    except Exception as e:
        print(f"âš ï¸ [Search Users] Postgres lookup lá»—i: {e}")

    # --- 2) Fallback: SQLite users.sqlite ---
    if not collected or len(collected) < 5:
        try:
            import task_manager as tm
            sqlite_users = await asyncio.to_thread(tm.get_all_users)
            if sqlite_users:
                # get_all_users chá»‰ tráº£ vá» email/name, thÃªm cá» máº·c Ä‘á»‹nh
                for user in sqlite_users:
                    if not any(u.get("email") == user.get("email") for u in collected):
                        enriched = {
                            "email": user.get("email"),
                            "name": user.get("name"),
                            "is_admin": user.get("is_admin", 0),
                            "is_active": 1
                        }
                        collected.append(enriched)
        except Exception as e:
            print(f"âš ï¸ [Search Users] SQLite fallback lá»—i: {e}")

    if not collected:
        return []

    # --- 3) Lá»c & xáº¿p háº¡ng theo má»©c Ä‘á»™ tÆ°Æ¡ng Ä‘á»“ng (cáº£i thiá»‡n) ---
    matches = []
    for user in collected:
        name = user.get("name") or ""
        email = user.get("email") or ""
        name_norm = unidecode.unidecode(name).lower()
        email_norm = unidecode.unidecode(email).lower()

        # Äiá»ƒm Æ°u tiÃªn: match chÃ­nh xÃ¡c, báº¯t Ä‘áº§u, chá»©a, hoáº·c fuzzy
        score = 0
        
        # Exact match (highest priority)
        if query_norm == name_norm or query_norm == email_norm:
            score += 10
        
        # Match full name or email contains query
        if query_norm in name_norm:
            score += 5
        if query_norm in email_norm:
            score += 4
        
        # Match name starts with query
        if name_norm.startswith(query_norm):
            score += 3
        
        # Match individual name parts (first, middle, last name)
        name_tokens = name_norm.split()
        for token in name_tokens:
            if token == query_norm:  # Exact token match
                score += 6
            elif token.startswith(query_norm):  # Token starts with query
                score += 4
            elif query_norm in token:  # Token contains query
                score += 2
        
        # Match email parts (before @)
        email_username = email_norm.split('@')[0]
        if query_norm == email_username:
            score += 5
        elif query_norm in email_username:
            score += 3
        
        matches.append((score, name.lower(), user))

    # Náº¿u táº¥t cáº£ score = 0, fallback fuzzy nháº¹ báº±ng difflib
    if matches and all(score == 0 for score, _, _ in matches):
        import difflib
        names_list = [unidecode.unidecode(u.get("name", "")).lower() for _, _, u in matches]
        close = set(difflib.get_close_matches(query_norm, names_list, n=10, cutoff=0.6))
        boosted = []
        for (score, name_sort, user) in matches:
            base_name_norm = unidecode.unidecode(user.get("name", "")).lower()
            if base_name_norm in close:
                boosted.append((score + 1, name_sort, user))
            else:
                boosted.append((score, name_sort, user))
        matches = boosted

    # Sáº¯p xáº¿p: Ä‘iá»ƒm cao trÆ°á»›c, sau Ä‘Ã³ tÃªn
    matches.sort(key=lambda item: (-item[0], item[1]))

    # Chá»‰ láº¥y cÃ¡c user cÃ³ Ä‘iá»ƒm > 0, náº¿u khÃ´ng thÃ¬ tráº£ top 10 Ä‘á»ƒ user tá»± chá»n
    filtered = [user for score, _, user in matches if score > 0]
    if not filtered:
        filtered = [user for _, _, user in matches]

    result = filtered[:20]
    print(f"âœ… [search_users_by_name] TÃ¬m tháº¥y {len(result)} users matching '{search_term}'")
    return result


async def ask_user_selection(users: List[Dict], context: str = "task") -> Optional[str]:
    """
    Hiá»ƒn thá»‹ TaskManagerGrid - unified component vá»›i user selection + task grid + filters.
    Returns: comma-separated emails (e.g., "user1@domain.com,user2@domain.com")
             or None if cancelled
    """
    if not users:
        return None
    
    # Get current user email
    user_email = cl.user_session.get("user_email", "")
    
    # Fetch all tasks created by current user
    import task_manager as tm
    all_tasks = tm.get_tasks(user_email)
    
    # Convert datetime objects to strings for JSON serialization (both users and tasks)
    def convert_datetime_to_str(obj):
        """Recursively convert datetime objects to strings in dict"""
        if isinstance(obj, dict):
            return {k: convert_datetime_to_str(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_datetime_to_str(item) for item in obj]
        elif isinstance(obj, datetime):
            return obj.strftime('%d/%m/%Y %H:%M')
        else:
            return obj
    
    users_clean = convert_datetime_to_str(users)
    tasks_clean = convert_datetime_to_str(all_tasks)
    
    # Send TaskFilterPanel (for user selection) + TaskGrid (with built-in filters)
    # When user is selected in TaskFilterPanel, it will update TaskGrid's assignedTo filter
    await cl.Message(
        content=f"ðŸ“Š **Quáº£n lÃ½ cÃ´ng viá»‡c** - TÃ¬m tháº¥y {len(users)} ngÆ°á»i dÃ¹ng vÃ  {len(all_tasks)} cÃ´ng viá»‡c",
        elements=[
            cl.CustomElement(
                name="TaskFilterPanel",
                props={
                    "users": users_clean,
                    "userEmail": user_email,
                    "targetId": "taskgrid-main",  # ID to communicate with TaskGrid
                    "preselectedUsers": users_clean  # Auto-select matched users
                }
            ),
            cl.CustomElement(
                name="TaskGrid",
                props={
                    "id": "taskgrid-main",
                    "title": f"ðŸ“‹ Danh sÃ¡ch cÃ´ng viá»‡c ({len(all_tasks)})",
                    "tasks": tasks_clean,
                    "stats": {},
                    "showFilters": True  # Show filters by default when called from user selection
                }
            )
        ]
    ).send()
    
    return None


def _vectorstore_query(vectorstore: Any, query_embeddings: list, n_results: int, where: dict = None, where_document: dict = None, include: list = None):
    """
    Universal vectorstore query wrapper - works with both ChromaDB and PGVector
    """
    try:
        # Try ChromaDB API first (if _collection exists)
        if hasattr(vectorstore, '_collection'):
            return _vectorstore_query(vectorstore, 
                query_embeddings=query_embeddings,
                n_results=n_results,
                where=where,
                where_document=where_document,
                include=include or ["documents", "metadatas"]
            )
        else:
            # PGVector API - use similarity search
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                # Convert query_embeddings to single vector
                query_vector = query_embeddings[0] if isinstance(query_embeddings, list) else query_embeddings
                
                # PGVector doesn't support where/where_document in the same way
                # Use similarity_search_with_score_by_vector
                results_with_scores = vectorstore.similarity_search_with_score_by_vector(
                    embedding=query_vector,
                    k=n_results,
                    filter=where  # PGVector uses 'filter' instead of 'where'
                )
                
                # Convert to ChromaDB-like format
                ids = []
                documents = []
                metadatas = []
                distances = []
                
                for doc, score in results_with_scores:
                    # Generate ID from metadata if available
                    doc_id = doc.metadata.get('id', doc.metadata.get('chroma_id', str(hash(doc.page_content))))
                    ids.append(doc_id)
                    documents.append(doc.page_content)
                    metadatas.append(doc.metadata)
                    distances.append(score)
                
                return {
                    "ids": [ids],
                    "documents": [documents],
                    "metadatas": [metadatas],
                    "distances": [distances]
                }
            else:
                raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
    except Exception as e:
        print(f"âŒ [VectorStore Query] Error: {e}")
        raise


def _vectorstore_get(vectorstore: Any, where: dict = None, where_document: dict = None, include: list = None, ids: list = None):
    """
    Universal vectorstore get wrapper - works with both ChromaDB and PGVector
    """
    try:
        if hasattr(vectorstore, '_collection'):
            return _vectorstore_get(vectorstore, 
                where=where,
                where_document=where_document,
                include=include or ["documents", "metadatas"],
                ids=ids
            )
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                # PGVector doesn't have direct get() - use similarity_search with large k
                if ids:
                    # Get specific IDs
                    docs = vectorstore.similarity_search("", k=10000, filter={"id": {"$in": ids}} if where else where)
                else:
                    docs = vectorstore.similarity_search("", k=10000, filter=where)
                
                result_ids = []
                result_docs = []
                result_metas = []
                
                for i, doc in enumerate(docs):
                    # DEBUG: Xem metadata structure
                    if i == 0:
                        print(f"[DEBUG _vectorstore_get] First doc metadata keys: {list(doc.metadata.keys())}")
                        print(f"[DEBUG _vectorstore_get] First doc metadata: {doc.metadata}")
                    
                    # Try different ID keys
                    doc_id = (doc.metadata.get("id") or 
                             doc.metadata.get("chroma_id") or 
                             doc.metadata.get("uuid") or
                             doc.metadata.get("doc_id") or
                             getattr(doc, 'id', ""))
                    
                    result_ids.append(doc_id)
                    result_docs.append(doc.page_content)
                    result_metas.append(doc.metadata)
                
                print(f"[DEBUG _vectorstore_get] Returning {len(result_ids)} docs, first 3 IDs: {result_ids[:3]}")
                
                return {
                    "ids": result_ids,
                    "documents": result_docs,
                    "metadatas": result_metas
                }
            else:
                raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
    except Exception as e:
        print(f"âŒ [VectorStore Get] Error: {e}")
        raise


def _vectorstore_delete(vectorstore: Any, ids: list):
    """
    Universal vectorstore delete wrapper - works with both ChromaDB and PGVector
    """
    try:
        if hasattr(vectorstore, '_collection'):
            _vectorstore_delete(vectorstore, ids=ids)
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                vectorstore.delete(ids=ids)
            else:
                raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
    except Exception as e:
        print(f"âŒ [VectorStore Delete] Error: {e}")
        raise


def _get_cached_file_list(vectorstore: Any, user_email: str) -> list:
    """
    (Má»šI - OPTIMIZATION)
    Láº¥y danh sÃ¡ch file vá»›i cache 5 giÃ¢y Ä‘á»ƒ trÃ¡nh query Chroma liÃªn tá»¥c.
    """
    global _FILE_LIST_CACHE
    import time
    
    cache_key = f"{user_email}_files"
    now = time.time()
    
    # Kiá»ƒm tra cache
    if cache_key in _FILE_LIST_CACHE:
        cached_data, cached_time = _FILE_LIST_CACHE[cache_key]
        if (now - cached_time) < _CACHE_TIMEOUT:
            print(f"[Cache HIT] DÃ¹ng cache cho {user_email}")
            return cached_data
    
    # Cache miss -> Query Chroma
    print(f"[Cache MISS] Query Chroma cho {user_email}")
    file_list = list_active_files(vectorstore)
    _FILE_LIST_CACHE[cache_key] = (file_list, now)
    
    return file_list
def _call_get_users_api() -> List[dict]:
    """
    (SYNC) Gá»i API getuserocrm. 
    Tráº£ vá» list user hoáº·c nÃ©m ra Exception náº¿u tháº¥t báº¡i.
    (Sá»¬A Lá»–I: Æ¯u tiÃªn tÃ¬m key 'data' theo cáº¥u trÃºc má»›i)
    """
    headers = {
        "Authorization": f"token {PUSH_API_TOKEN}",
    }
    print("ðŸ“ž [Sync] Äang gá»i API láº¥y danh sÃ¡ch user (dÃ¹ng GET)...")
    try:
        resp = PUSH_SESSION.get( 
            GETUSER_API_URL,
            headers=headers,
            timeout=(3.05, PUSH_TIMEOUT),
            verify=PUSH_VERIFY_TLS,
        )
        
        if 200 <= resp.status_code < 300:
            data = resp.json()
            
            # --- LOGIC Xá»¬ LÃ ÄÃƒ Cáº¬P NHáº¬T (Æ¯u tiÃªn 'data') ---

            # 1. (Má»šI) Xá»­ lÃ½ cáº¥u trÃºc {'data': [...]} (Theo thÃ´ng tin má»›i nháº¥t)
            if isinstance(data, dict) and 'data' in data:
                # Äáº£m báº£o "data" lÃ  list, náº¿u khÃ´ng cÅ©ng tráº£ vá» rá»—ng
                print("âœ… [Sync] API tráº£ vá» cáº¥u trÃºc {'data': [...]}. Äang xá»­ lÃ½...")
                return data['data'] if isinstance(data['data'], list) else []

            # 2. (Standard Frappe) {"message": [...]}
            if isinstance(data, dict) and 'message' in data:
                # Äáº£m báº£o "message" lÃ  list, náº¿u khÃ´ng cÅ©ng tráº£ vá» rá»—ng
                print("âœ… [Sync] API tráº£ vá» cáº¥u trÃºc {'message': [...]}. Äang xá»­ lÃ½...")
                return data['message'] if isinstance(data['message'], list) else []

            # 3. (Standard API) [...] (bao gá»“m cáº£ máº£ng rá»—ng [])
            if isinstance(data, list):
                print("âœ… [Sync] API tráº£ vá» cáº¥u trÃºc máº£ng [...]. Äang xá»­ lÃ½...")
                return data

            # 4. Xá»­ lÃ½ lá»—i trong log: {}
            if isinstance(data, dict) and not data:
                print("âš ï¸ [Sync] API tráº£ vá» {} (dict rá»—ng). Coi nhÆ° danh sÃ¡ch trá»‘ng.")
                return [] # Tráº£ vá» máº£ng rá»—ng (an toÃ n)

            # 5. Náº¿u khÃ´ng khá»›p 4 trÆ°á»ng há»£p trÃªn -> BÃ¡o lá»—i
            raise ValueError(f"API tráº£ vá» dá»¯ liá»‡u khÃ´ng mong Ä‘á»£i (khÃ´ng pháº£i list, dict 'data', dict 'message', hay dict rá»—ng): {str(data)[:200]}")
            
        else:
            # NÃ©m lá»—i náº¿u API tháº¥t báº¡i (4xx, 5xx)
            raise requests.RequestException(f"API Error {resp.status_code}: {resp.text[:300]}")
            
    except Exception as e:
        print(f"âŒ [Sync] Lá»—i nghiÃªm trá»ng khi gá»i API User: {e}")
        raise # NÃ©m lá»—i ra Ä‘á»ƒ hÃ m sync_users báº¯t
    
    
    
@cl.password_auth_callback
async def auth_callback(email: str, password: str) -> Optional[cl.User]:
    """
    ÄÃ¢y lÃ  hÃ m xÃ¡c thá»±c Má»šI, Ä‘Æ°á»£c Chainlit 2.x gá»i tá»± Ä‘á»™ng.
    """
    print(f"[Auth] Chainlit Ä‘ang thá»­ Ä‘Äƒng nháº­p cho: {email}")
    
    # 1. Gá»i hÃ m CSDL cÅ© cá»§a chÃºng ta
    user_data = await asyncio.to_thread(authenticate_user, email, password)
    
    if user_data:
        # 2. ÄÄƒng nháº­p thÃ nh cÃ´ng: Tráº£ vá» má»™t Ä‘á»‘i tÆ°á»£ng cl.User
        # Chainlit sáº½ tá»± Ä‘á»™ng lÆ°u user nÃ y vÃ o session vÃ  cookie
        print(f"[Auth] ÄÄƒng nháº­p thÃ nh cÃ´ng cho: {email}")
        return cl.User(identifier=user_data["email"])
    else:
        # 3. ÄÄƒng nháº­p tháº¥t báº¡i
        print(f"[Auth] ÄÄƒng nháº­p tháº¥t báº¡i cho: {email}")
        return None

def get_user_by_email(email: str) -> Optional[dict]:
    """(Má»šI) Láº¥y thÃ´ng tin user (dáº¡ng dict) tá»« CSDL báº±ng email."""
    try:
        conn = _get_user_db_conn()
        conn.row_factory = sqlite3.Row # Tráº£ vá» dáº¡ng dict
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email.lower(),))
        user = cursor.fetchone()
        conn.close()
        return dict(user) if user else None
    except Exception as e:
        print(f"[Auth] Lá»—i get_user_by_email: {e}")
        return None
    
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 172)

# ðŸš€ V106: CHAT PROFILES (Thay tháº¿ toggle mode cÅ©)
@cl.set_chat_profiles
async def chat_profile():
    """
    Äá»‹nh nghÄ©a 2 profiles: AGENT vÃ  SELL
    User chá»n profile tá»« UI (gÃ³c trÃªn bÃªn pháº£i)
    """
    return [
        cl.ChatProfile(
            name="AGENT",
            markdown_description="ðŸ¤– **Agent Mode** - Trá»£ lÃ½ thÃ´ng minh vá»›i Ä‘áº§y Ä‘á»§ tools (ghi chÃº, lá»‹ch nháº¯c, file, ...)",
            icon="/public/logo_ai.png",
        ),
        cl.ChatProfile(
            name="SELL",
            markdown_description="ðŸ›ï¸ **Sell Mode** - ChuyÃªn viÃªn tÆ° váº¥n bÃ¡n hÃ ng (sáº£n pháº©m, doanh sá»‘, khÃ¡ch hÃ ng)",
            icon="/public/logo_ai.png",
        ),
    ]

@cl.on_chat_start
async def on_start_after_login():
    """
    HÃ m nÃ y CHá»ˆ CHáº Y SAU KHI @cl.password_auth_callback thÃ nh cÃ´ng.
    (V106: Láº¥y chat profile Ä‘á»ƒ xÃ¡c Ä‘á»‹nh mode)
    """
    
    # ðŸš€ V106: Láº¥y chat profile (AGENT hoáº·c SELL)
    chat_profile = cl.user_session.get("chat_profile")
    current_mode = "AGENT"  # Máº·c Ä‘á»‹nh
    
    if chat_profile == "SELL":
        current_mode = "SELL"
        print(f"ðŸ›ï¸ [Session] User chá»n SELL Mode")
    else:
        current_mode = "AGENT"
        print(f"ðŸ¤– [Session] User chá»n AGENT Mode (default)")
    
    # LÆ°u mode vÃ o session
    cl.user_session.set("mode", current_mode)
    
    # ðŸ”¥ V108: LÆ°u metadata cho chat history
    # Chainlit sáº½ tá»± Ä‘á»™ng lÆ°u metadata nÃ y vÃ o database
    thread = cl.user_session.get("thread")
    if thread:
        thread["metadata"] = {
            "chat_profile": current_mode,
            "created_at": datetime.now(VN_TZ).isoformat()
        }
    
    # 1. Láº¥y user object
    user = cl.user_session.get("user")
    if not user:
        await cl.Message(content="Lá»—i: KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin user sau khi Ä‘Äƒng nháº­p.",).send()
        return

    print(f"[Session] ÄÃ£ Ä‘Äƒng nháº­p. Báº¯t Ä‘áº§u setup cho: {user.identifier}")
    # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (THÃŠM 5 DÃ’NG NÃ€Y VÃ€O ÄÃ‚Y) ðŸš€ ---
    # ID nÃ y dÃ¹ng Ä‘á»ƒ phÃ¢n biá»‡t cÃ¡c tab/káº¿t ná»‘i cá»§a CÃ™NG 1 user
    # (DÃ¹ng cho HÃ ng Ä‘á»£i vÃ  Nháº¯c leo thang)
    internal_session_id = str(uuid.uuid4())
    cl.user_session.set("chainlit_internal_id", internal_session_id)
    print(f"âœ… [Session] ÄÃ£ táº¡o Internal ID (Tab ID): {internal_session_id}")
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
    # --- ðŸš€ Báº®T Äáº¦U Cáº¬P NHáº¬T ðŸš€ ---
    # 1b. Láº¥y quyá»n Admin VÃ€ TÃŠN tá»« CSDL
    try:
        user_db_data = await asyncio.to_thread(get_user_by_email, user.identifier)
        
        is_admin = (user_db_data and user_db_data.get('is_admin') == 1)
        # Láº¥y tÃªn (hoáº·c chuá»—i rá»—ng náº¿u khÃ´ng cÃ³)
        user_name = (user_db_data and user_db_data.get('name')) or "" 
        
        cl.user_session.set("is_admin", is_admin)
        cl.user_session.set("user_name", user_name) # <-- LÆ¯U TÃŠN VÃ€O SESSION
        
        if is_admin:
            print(f"ðŸ”‘ [Session] User {user.identifier} LÃ€ ADMIN (Name: '{user_name}').")
        else:
             print(f"[Session] User {user.identifier} lÃ  user thÆ°á»ng (Name: '{user_name}').")
             
    except Exception as e:
        print(f"âŒ [Session] Lá»—i khi kiá»ƒm tra quyá»n/tÃªn admin: {e}")
        cl.user_session.set("is_admin", False)
        cl.user_session.set("user_name", "") # Äáº·t lÃ  rá»—ng náº¿u lá»—i
    # --- ðŸš€ Káº¾T THÃšC Cáº¬P NHáº¬T ðŸš€ ---

    # Sá»¬A Lá»–I: DÃ²ng 374-380 (app.py)

    user_dict = cl.user_session.get("user")
    if not user_dict:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin user.").send()
        return

    # Sá»¬A: user_dict lÃ  object User (khÃ´ng pháº£i dict), dÃ¹ng .identifier thay vÃ¬ .get()
    user_email = user_dict.identifier if hasattr(user_dict, 'identifier') else "unknown@example.com"
    user_email = user_email.lower()  # Chuáº©n hÃ³a email (lowercase)

    cl.user_session.set("user_email", user_email)  # LÆ°u email vÃ o session
    cl.user_session.set("user_id_str", user_email)  # CÅ©ng lÆ°u vÃ o user_id_str cho consistency
    print(f"âœ… [on_chat_start] User email: {user_email}")
    # --- V108: Capture event loop & Ä‘áº£m báº£o Broadcaster cháº¡y náº¿u queue Ä‘Ã£ lazy init trÆ°á»›c khi login ---
    try:
        global _MAIN_EVENT_LOOP, GLOBAL_MESSAGE_QUEUE, POLLER_STARTED, PENDING_BROADCASTS
        _MAIN_EVENT_LOOP = asyncio.get_running_loop()
        # Náº¿u queue Ä‘Ã£ Ä‘Æ°á»£c lazy init bá»Ÿi scheduler job (chÆ°a cÃ³ poller) thÃ¬ khá»Ÿi Ä‘á»™ng poller ngay
        if GLOBAL_MESSAGE_QUEUE and not POLLER_STARTED:
            asyncio.create_task(global_broadcaster_poller())
            POLLER_STARTED = True
            print("âœ… [Global] Broadcaster Poller khá»Ÿi Ä‘á»™ng sau lazy init (post-login).")
    except Exception as e:
        print(f"âš ï¸ [Global] KhÃ´ng thá»ƒ capture event loop ban Ä‘áº§u: {e}")
    
    # --- KHá»žI Táº O SHARED VECTORSTORE (PostgreSQL with pgvector extension) ---
    global _SHARED_VECTORSTORE_CL
    
    if _SHARED_VECTORSTORE_CL is None:
        print("[Shared DB] Äang khá»Ÿi táº¡o Shared VectorStore láº§n Ä‘áº§u...")
        try:
            # PostgreSQL VectorStore vá»›i pgvector extension (hiá»‡u suáº¥t tá»‘i Æ°u)
            connection_string = get_postgres_connection_string()
            _SHARED_VECTORSTORE_CL = PGVector(
                connection=connection_string,
                embeddings=embeddings,
                collection_name=_PGVECTOR_COLLECTION_NAME,
                use_jsonb=True,
                pre_delete_collection=False,  # Giá»¯ collection cÅ©
            )
            print(f"âœ… [PostgreSQL] Shared VectorStore Ä‘Ã£ khá»Ÿi táº¡o (pgvector extension enabled)")
        except Exception as e:
            print(f"âŒ [PostgreSQL] Lá»—i khá»Ÿi táº¡o VectorStore: {e}")
            raise  # KhÃ´ng fallback, báº¯t buá»™c dÃ¹ng PostgreSQL
    else:
        print(f"[Shared DB] Sá»­ dá»¥ng láº¡i Shared VectorStore Ä‘Ã£ cÃ³ (user: {user_email})")
    
    # LÆ°u vÃ o session
    cl.user_session.set("vectorstore", _SHARED_VECTORSTORE_CL)
    retriever = _SHARED_VECTORSTORE_CL.as_retriever(search_kwargs={"k": 100})
    cl.user_session.set("retriever", retriever)
    
    print(f"âœ… VectorStore cho user '{user_email}' Ä‘Ã£ sáºµn sÃ ng (mode=Similarity K=100)")
    
    # 2. Khá»Ÿi táº¡o Tá»•ng Ä‘Ã i - Gá»i idempotent init function
    _init_global_queue()
    
    global NOTIFICATION_POLLER_STARTED
    if not NOTIFICATION_POLLER_STARTED:
        try:
            asyncio.create_task(task_notification_poller())
            NOTIFICATION_POLLER_STARTED = True
            print("âœ… [Global] ÄÃ£ khá»Ÿi Ä‘á»™ng TASK NOTIFICATION POLLER.")
        except Exception as e:
            print(f"âŒ [Global] Lá»—i khá»Ÿi Ä‘á»™ng Task Notification Poller: {e}")

    # DEBUG: Check user_id_str before starting poller
    user_id_str_check = cl.user_session.get("user_id_str")
    print(f"[DEBUG on_chat_start] user_id_str = {user_id_str_check}")
    print(f"[DEBUG on_chat_start] ACTIVE_SESSION_QUEUES before poller: {list(ACTIVE_SESSION_QUEUES.keys())}")
    
    # 4. Khá»Ÿi Ä‘á»™ng subscriber poller Ä‘á»ƒ nháº­n push notifications
    poller_task = asyncio.create_task(session_receiver_poller())
    cl.user_session.set("poller_task", poller_task)  # LÆ°u task Ä‘á»ƒ trÃ¡nh bá»‹ garbage collected
    print("âœ… [on_chat_start] ÄÃ£ khá»Ÿi Ä‘á»™ng session_receiver_poller")
    
    # 5. Gá»i hÃ m setup chat chÃ­nh
    await setup_chat_session(user)
    
    # 6. Check for pending programmatic message from API
    try:
        response = requests.post(
            "http://127.0.0.1:8001/api/get-pending-message",
            json={"user_email": user.identifier},
            timeout=2
        )
        if response.ok:
            result = response.json()
            if result.get("success") and result.get("message"):
                pending_msg = result["message"]
                print(f"[on_chat_start] Found pending message: {pending_msg['text']}")
                
                # Create a fake message object and process it through on_message
                fake_message = type('obj', (object,), {
                    'content': pending_msg['text'],
                    'elements': []
                })()
                
                # Process through on_message handler
                await on_message(fake_message)
    except Exception as e:
        print(f"[on_chat_start] Could not check pending messages: {e}")

@cl.on_chat_resume
async def on_chat_resume(thread: dict):
    """
    ðŸ”¥ V108: Chat History Resume
    Callback nÃ y Ä‘Æ°á»£c gá»i khi user click vÃ o má»™t cuá»™c há»™i thoáº¡i cÅ© trong sidebar
    """
    print(f"ðŸ“‚ [Chat Resume] Loading thread: {thread.get('id', 'unknown')}")
    print(f"ðŸ“‚ [Chat Resume] Thread name: {thread.get('name', 'Untitled')}")
    print(f"ðŸ“‚ [Chat Resume] User ID: {thread.get('userId', 'unknown')}")
    
    # 1. Láº¥y user object
    user = cl.user_session.get("user")
    if not user:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin user khi resume chat.").send()
        return
    
    # 2. Táº¡o internal session ID má»›i cho tab nÃ y
    internal_session_id = str(uuid.uuid4())
    cl.user_session.set("chainlit_internal_id", internal_session_id)
    print(f"âœ… [Chat Resume] Internal ID: {internal_session_id}")
    
    # 3. Láº¥y chat profile tá»« thread metadata (náº¿u cÃ³)
    metadata = thread.get("metadata", {})
    chat_profile = metadata.get("chat_profile", "AGENT")
    cl.user_session.set("mode", chat_profile)
    cl.user_session.set("chat_profile", chat_profile)
    print(f"ðŸ”„ [Chat Resume] Mode: {chat_profile}")
    
    # 4. Láº¥y quyá»n admin vÃ  tÃªn user
    user_email = user.identifier.lower()
    cl.user_session.set("user_email", user_email)
    cl.user_session.set("user_id_str", user_email)
    
    try:
        user_db_data = await asyncio.to_thread(get_user_by_email, user.identifier)
        is_admin = (user_db_data and user_db_data.get('is_admin') == 1)
        user_name = (user_db_data and user_db_data.get('name')) or ""
        
        cl.user_session.set("is_admin", is_admin)
        cl.user_session.set("user_name", user_name)
        
        # ðŸš€ Load persistent session
        session_id = f"persistent_{user_email.replace('@', '_at_').replace('.', '_')}"
        chat_history = load_chat_history(user_email, session_id)
        cl.user_session.set("session_id", session_id)
        cl.user_session.set("chat_history", chat_history)
        
        if chat_history:
            print(f"âœ… [Chat Resume] Loaded {len(chat_history)} messages from persistent session")
        else:
            print(f"âœ… [Chat Resume] New persistent session created")
        print(f"ðŸ‘¤ [Chat Resume] User: {user.identifier}, Admin: {is_admin}, Name: {user_name}")
    except Exception as e:
        print(f"âŒ [Chat Resume] Lá»—i khi láº¥y user data: {e}")
    
    # 5. Setup láº¡i chat session (agent, vectorstore, etc.)
    await setup_chat_session(user)
    
    # 6. Gá»­i message thÃ´ng bÃ¡o Ä‘Ã£ load xong
    await cl.Message(
        content=f"âœ… ÄÃ£ táº£i láº¡i cuá»™c há»™i thoáº¡i: **{thread.get('name', 'Untitled')}**"
    ).send()
    
    
async def call_maybe_async(fn, *args, **kwargs):
    """Gá»i hÃ m sync/async Ä‘á»u Ä‘Æ°á»£c: náº¿u sync thÃ¬ bá»c báº±ng cl.make_async."""
    if asyncio.iscoroutinefunction(fn):
        return await fn(*args, **kwargs)
    return await cl.make_async(fn)(*args, **kwargs)
def _get_user_db_conn():
    """Táº¡o káº¿t ná»‘i CSDL user."""
    return sqlite3.connect(USERS_DB_FILE)

# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 204)
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 290)

def _update_user_db_schema():
    """Helper: Äáº£m báº£o cá»™t is_admin, is_active VÃ€ name tá»“n táº¡i (dÃ¹ng PRAGMA)."""
    conn = None
    try:
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        
        # 1. Láº¥y thÃ´ng tin schema
        cursor.execute("PRAGMA table_info(users);")
        columns = [row[1] for row in cursor.fetchall()] # row[1] lÃ  tÃªn cá»™t
        
        # 2. Kiá»ƒm tra 'is_admin'
        if 'is_admin' not in columns:
            print("âš ï¸ [Auth] PhÃ¡t hiá»‡n CSDL cÅ©, Ä‘ang thÃªm cá»™t 'is_admin'...")
            cursor.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0 NOT NULL")
            conn.commit()
            print("âœ… [Auth] ÄÃ£ thÃªm cá»™t 'is_admin'.")
            
        # 3. Kiá»ƒm tra 'is_active'
        if 'is_active' not in columns:
            print("âš ï¸ [Auth] PhÃ¡t hiá»‡n CSDL cÅ©, Ä‘ang thÃªm cá»™t 'is_active'...")
            cursor.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 0 NOT NULL")
            conn.commit()
            print("âœ… [Auth] ÄÃ£ thÃªm cá»™t 'is_active'.")
            
        # 4. (Má»šI) Kiá»ƒm tra 'name'
        if 'name' not in columns:
            print("âš ï¸ [Auth] PhÃ¡t hiá»‡n CSDL cÅ©, Ä‘ang thÃªm cá»™t 'name'...")
            cursor.execute("ALTER TABLE users ADD COLUMN name TEXT") # Máº·c Ä‘á»‹nh lÃ  NULL
            conn.commit()
            print("âœ… [Auth] ÄÃ£ thÃªm cá»™t 'name'.")
            
    except Exception as e_pragma:
        print(f"âŒ [Auth] Lá»—i khi kiá»ƒm tra schema CSDL 'users': {e_pragma}")
    finally:
        if conn: 
            conn.close()
            
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 226)
# (DÃ¡n hÃ m má»›i nÃ y vÃ o khoáº£ng dÃ²ng 370)

def _update_task_db_schema():
    """Helper: Äáº£m báº£o cá»™t description tá»“n táº¡i trong user_tasks."""
    conn = None
    try:
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        
        # 1. Láº¥y thÃ´ng tin schema
        cursor.execute("PRAGMA table_info(user_tasks);")
        columns = [row[1] for row in cursor.fetchall()] # row[1] lÃ  tÃªn cá»™t
        
        # 2. (Má»šI) Kiá»ƒm tra 'description'
        if 'description' not in columns:
            print("âš ï¸ [Auth/Task] PhÃ¡t hiá»‡n CSDL cÅ©, Ä‘ang thÃªm cá»™t 'description' vÃ o 'user_tasks'...")
            cursor.execute("ALTER TABLE user_tasks ADD COLUMN description TEXT") # Máº·c Ä‘á»‹nh lÃ  NULL
            conn.commit()
            print("âœ… [Auth/Task] ÄÃ£ thÃªm cá»™t 'description'.")
            
    except Exception as e_pragma:
        print(f"âŒ [Auth/Task] Lá»—i khi kiá»ƒm tra schema CSDL 'user_tasks': {e_pragma}")
    finally:
        if conn: 
            conn.close()
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 226)

def init_user_db():
    """
    Khá»Ÿi táº¡o báº£ng users VÃ€ THÃŠM Cá»˜T is_admin, is_active, name.
    (Sá»¬A Lá»–I: CHá»ˆ cháº¡y sync blocking Náº¾U CSDL khÃ´ng tá»“n táº¡i.)
    """
    
    # --- BÆ¯á»šC 1: Kiá»ƒm tra xem file CSDL Ä‘Ã£ tá»“n táº¡i chÆ°a ---
    db_existed = os.path.exists(USERS_DB_FILE)
    if db_existed:
        print(f"â„¹ï¸ [Auth] ÄÃ£ phÃ¡t hiá»‡n file CSDL: {USERS_DB_FILE}")
    else:
        print(f"âš ï¸ [Auth] KHÃ”NG tÃ¬m tháº¥y file CSDL. Sáº½ táº¡o má»›i VÃ€ cháº¡y sync blocking.")
    # ---------------------------------------------------

    conn = _get_user_db_conn()
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        login_token TEXT,
        token_expiry DATETIME,
        is_admin INTEGER DEFAULT 0 NOT NULL,
        is_active INTEGER DEFAULT 0 NOT NULL,
        name TEXT
    );
    """)
    
    # Táº¡o báº£ng lÆ°u FCM tokens
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fcm_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT NOT NULL,
        fcm_token TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_email, fcm_token)
    );
    """)
    conn.commit()
    conn.close()
    # === Má»šI: ThÃªm báº£ng cho Checklist CÃ´ng viá»‡c (V2: Priority + Tags + Assign) ===
    conn = _get_user_db_conn() # Má»Ÿ láº¡i káº¿t ná»‘i
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        due_date DATETIME NOT NULL,
        is_completed INTEGER DEFAULT 0 NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        recurrence_rule TEXT,
        scheduler_job_id TEXT,
        priority TEXT DEFAULT 'medium',
        tags TEXT,
        assigned_to TEXT,
        assigned_by TEXT
    );
    """)
    conn.commit()
    conn.close()
    # === Káº¿t thÃºc thÃªm báº£ng ===
    
    # Cháº¡y hÃ m helper Ä‘á»ƒ cáº­p nháº­t schema (dÃ²ng nÃ y Ä‘Ã£ cÃ³ sáºµn)
    _update_user_db_schema()
    _update_task_db_schema() # <-- THÃŠM DÃ’NG NÃ€Y
    
    print(f"âœ… [Auth] CSDL User Ä‘Ã£ sáºµn sÃ ng (cÃ³ cá»™t is_admin, is_active, name) táº¡i {USERS_DB_FILE}")
    
    # --- BÆ¯á»šC 2: CHá»ˆ cháº¡y sync blocking náº¿u CSDL LÃ€ Má»šI ---
    if not db_existed:
        try:
            print("ðŸ”„ [Startup Sync] CSDL má»›i, Ä‘ang cháº¡y Ä‘á»“ng bá»™ láº§n Ä‘áº§u tiÃªn (blocking)...")
            # Gá»i hÃ m sync (blocking) NGAY Láº¬P Tá»¨C
            _sync_users_from_api_sync()
            print("âœ… [Startup Sync] Äá»“ng bá»™ láº§n Ä‘áº§u hoÃ n táº¥t.")
        except Exception as e_startup_sync:
            print(f"âŒ [Startup Sync] Lá»—i Ä‘á»“ng bá»™ láº§n Ä‘áº§u: {e_startup_sync}")
    else:
        print("â„¹ï¸ [Startup Sync] CSDL Ä‘Ã£ tá»“n táº¡i, bá» qua sync blocking (Scheduler sáº½ cháº¡y sau 5s).")
    # ----------------------------------------------------


def create_user(email: str, password: str) -> Tuple[bool, str]:
    """Táº¡o user má»›i. Tráº£ vá» (True/False, ThÃ´ng bÃ¡o)."""
    if not email or not password:
        return False, "Email vÃ  máº­t kháº©u khÃ´ng Ä‘Æ°á»£c rá»—ng."
    try:
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        hashed_pw = generate_password_hash(password)
        cursor.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (email.lower(), hashed_pw))
        conn.commit()
        conn.close()
        return True, "Táº¡o tÃ i khoáº£n thÃ nh cÃ´ng."
    except sqlite3.IntegrityError:
        conn.close()
        return False, "Email nÃ y Ä‘Ã£ tá»“n táº¡i."
    except Exception as e:
        conn.close()
        return False, f"Lá»—i khi táº¡o tÃ i khoáº£n: {e}"

# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 269)

def authenticate_user(email: str, password: str) -> Optional[dict]:
    """
    Kiá»ƒm tra email/password VÃ€ TRáº NG THÃI is_active.
    Tráº£ vá» dict user náº¿u Ä‘Ãºng, None náº¿u sai.
    """
    try:
        conn = _get_user_db_conn()
        conn.row_factory = sqlite3.Row # Tráº£ vá» dáº¡ng dict
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email.lower(),))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user["password_hash"], password):
            # --- Má»šI: KIá»‚M TRA IS_ACTIVE ---
            if user["is_active"] == 1:
                return dict(user) # ÄÄƒng nháº­p thÃ nh cÃ´ng
            else:
                # Máº­t kháº©u Ä‘Ãºng, nhÆ°ng tÃ i khoáº£n bá»‹ khÃ³a
                print(f"[Auth] Lá»—i: User {email} Ä‘Äƒng nháº­p (Ä‘Ãºng pass) nhÆ°ng tÃ i khoáº£n Ä‘Ã£ bá»‹ VÃ” HIá»†U HÃ“A (is_active=0).")
                return None # Tháº¥t báº¡i
        
        # Máº­t kháº©u sai hoáº·c user khÃ´ng tá»“n táº¡i
        return None
        
    except Exception as e:
        print(f"[Auth] Lá»—i authenticate_user: {e}")
        return None
    
    
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 350)

def _get_note_by_id_db(vectorstore: Any, doc_id: str) -> Optional[str]:
    """(SYNC) Láº¥y ná»™i dung vÄƒn báº£n Ä‘áº§y Ä‘á»§ cá»§a 1 doc_id."""
    try:
        result = _vectorstore_get(
            vectorstore,
            ids=[doc_id],
            include=["documents"]
        )
        docs = decode_utf8_safe(result.get("documents", []))
        if docs:
            return docs[0]
        return None
    except Exception as e:
        print(f"âŒ Lá»—i _get_note_by_id_db: {e}")
        return None
def _delete_task_by_title_db(user_email: str, title_query: str) -> int:
    """(SYNC) TÃ¬m vÃ  xÃ³a (cÃ¡c) cÃ´ng viá»‡c CHÆ¯A HOÃ€N THÃ€NH khá»›p vá»›i tÃªn."""
    conn = _get_user_db_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. TÃ¬m táº¥t cáº£ cÃ¡c task CHÆ¯A HOÃ€N THÃ€NH khá»›p vá»›i query
    # (DÃ¹ng LIKE Ä‘á»ƒ khá»›p má»™t pháº§n, vÃ­ dá»¥ "bÃ¡o cÃ¡o" sáº½ khá»›p "hoÃ n thÃ nh bÃ¡o cÃ¡o")
    query = "SELECT id FROM user_tasks WHERE user_email = ? AND title LIKE ? AND is_completed = 0"
    params = (user_email.lower(), f"%{title_query}%")
    
    cursor.execute(query, params)
    tasks_to_delete = cursor.fetchall()
    
    if not tasks_to_delete:
        conn.close()
        return 0 # KhÃ´ng tÃ¬m tháº¥y gÃ¬

    deleted_count = 0
    # 2. Láº·p qua vÃ  xÃ³a tá»«ng cÃ¡i (Ä‘á»ƒ nÃ³ há»§y job scheduler)
    for task in tasks_to_delete:
        task_id = task['id']
        # Gá»i hÃ m xÃ³a an toÃ n (_delete_task_db) mÃ  chÃºng ta Ä‘Ã£ cÃ³
        if _delete_task_db(task_id, user_email):
            deleted_count += 1
            
    conn.close() # _delete_task_db tá»± má»Ÿ/Ä‘Ã³ng, nhÆ°ng ta Ä‘Ã³ng á»Ÿ Ä‘Ã¢y cho cháº¯c
    print(f"[TaskDB] ÄÃ£ xÃ³a {deleted_count} cÃ´ng viá»‡c báº±ng tÃªn: '{title_query}'")
    return deleted_count
# (DÃ¡n hÃ m Má»šI nÃ y vÃ o khoáº£ng dÃ²ng 520)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 520)
def _delete_note_by_content_db(
    vectorstore: Any, 
    llm: ChatOpenAI, # <-- 1. THÃŠM LLM
    content_query: str, 
    dry_run: bool = False
) -> Union[int, List[str]]:
    """
    (NÃ‚NG Cáº¤P Láº¦N 4: LLM Filter - Theo yÃªu cáº§u cá»§a user)
    B1: Vector Search (TÃ¬m gáº§n giá»‘ng).
    B2: Lá»c rÃ¡c (Python).
    B3: DÃ¹ng LLM lá»c thÃ´ng minh (Giáº£i quyáº¿t nhiá»…u ngá»¯ nghÄ©a).
    """
    try:
        # --- BÆ¯á»šC 1: TÃŒM Gáº¦N GIá»NG (VECTOR SEARCH) ---
        query_vector = embeddings.embed_query(content_query)
        results = _vectorstore_query(
            vectorstore,
            query_embeddings=[query_vector],
            n_results=20,  # Láº¥y 20 á»©ng viÃªn
            include=["documents"]
        )
        
        ids_to_process = results.get("ids", [[]])[0]
        docs_to_process = decode_utf8_safe(results.get("documents", [[]])[0])

        if not ids_to_process:
            return [] if dry_run else 0
            
        # --- BÆ¯á»šC 2: Lá»ŒC Bá»Ž RÃC Báº°NG PYTHON (Lá»c cÆ¡ báº£n) ---
        # (Lá»c bá» FACT, FILE, v.v... Ä‘á»ƒ LLM khÃ´ng bá»‹ nhiá»…u)
        candidate_notes = []
        for doc_id, content in zip(ids_to_process, docs_to_process):
            if not content: continue
            if content.startswith("[FILE]") or \
               content.startswith("[IMAGE]") or \
               content.startswith("[REMINDER_") or \
               content.startswith("[ERROR_PROCESSING_FILE]") or \
               content.startswith("[FILE_UNSUPPORTED]") or \
               content.startswith("TrÃ­ch tá»« tÃ i liá»‡u:") or \
               content.startswith("[WEB_LINK]") or \
               content.startswith("Link video YouTube Ä‘Ã£ lÆ°u:") or \
               content.startswith("Link trang web Ä‘Ã£ lÆ°u:") or \
               content.startswith("FACT:"):
                continue
            # ÄÃ¢y lÃ  ghi chÃº vÄƒn báº£n thuáº§n tÃºy -> thÃªm vÃ o danh sÃ¡ch á»©ng viÃªn
            candidate_notes.append({"id": doc_id, "doc": content})

        if not candidate_notes:
            return [] if dry_run else 0 # KhÃ´ng cÃ³ á»©ng viÃªn nÃ o

        # --- BÆ¯á»šC 3: DÃ™NG LLM Lá»ŒC THÃ”NG MINH (Ã cá»§a báº¡n) ---
        # (HÃ m nÃ y cháº¡y sync, dÃ¹ng llm.invoke)
        filtered_results = _llm_filter_for_deletion(
            llm, content_query, candidate_notes
        )
        
        if not filtered_results:
            return [] if dry_run else 0 # LLM Ä‘Ã£ lá»c háº¿t

        # --- BÆ¯á»šC 4: TRáº¢ Vá»€ Káº¾T QUáº¢ ÄÃƒ Lá»ŒC ---
        if dry_run:
            print(f"[NoteDB] DryRun (LLM): TÃ¬m tháº¥y {len(filtered_results)} ghi chÃº cho: '{content_query}'")
            return [r['doc'] for r in filtered_results]
        else:
            ids_to_delete = [r['id'] for r in filtered_results]
            _vectorstore_delete(vectorstore, ids=ids_to_delete)
            print(f"[NoteDB] ÄÃ£ xÃ³a {len(ids_to_delete)} ghi chÃº (LLM): '{content_query}'")
            return len(ids_to_delete)
        
    except Exception as e:
        print(f"âŒ Lá»—i _delete_note_by_content_db (LLM):")
        traceback.print_exc()
        return [] if dry_run else 0
    
    
def _find_tasks_by_title_db(user_email: str, title_query: str) -> List[dict]:
    """
    (NÃ‚NG Cáº¤P) (SYNC) Chá»‰ TÃŒM (khÃ´ng xÃ³a) cÃ¡c cÃ´ng viá»‡c CHÆ¯A HOÃ€N THÃ€NH.
    (Sá»¬A Lá»–I: DÃ¹ng unidecode Ä‘á»ƒ tÃ¬m kiáº¿m khÃ´ng phÃ¢n biá»‡t dáº¥u.)
    """
    
    # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (Accent-insensitive) ðŸš€ ---
    conn = _get_user_db_conn()
    
    # 1. (Má»šI) ÄÄƒng kÃ½ hÃ m unidecode vá»›i SQLite
    # (Chá»‰ cÃ³ tÃ¡c dá»¥ng trÃªn 'conn' nÃ y)
    try:
        conn.create_function("unidecode", 1, unidecode.unidecode)
        use_unidecode = True
        print("[TaskFinder] ÄÃ£ Ä‘Äƒng kÃ½ unidecode (tÃ¬m kiáº¿m khÃ´ng dáº¥u).")
    except Exception as e:
        print(f"âš ï¸ Lá»—i khi Ä‘Äƒng kÃ½ unidecode (sáº½ dÃ¹ng LIKE): {e}")
        use_unidecode = False
        
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 2. (Má»šI) Chuáº©n bá»‹ query vÃ  params
    if use_unidecode:
        # Query thÃ´ng minh (khÃ´ng phÃ¢n biá»‡t dáº¥u)
        query = "SELECT id, title, description FROM user_tasks WHERE user_email = ? AND unidecode(title) LIKE ? AND is_completed = 0"
        # Chuáº©n bá»‹ query (cÅ©ng khÃ´ng dáº¥u, vÃ  thÃªm %%)
        safe_query_param = f"%{unidecode.unidecode(title_query)}%"
        params = (user_email.lower(), safe_query_param)
    else:
        # Query cÅ© (dá»± phÃ²ng)
        query = "SELECT id, title, description FROM user_tasks WHERE user_email = ? AND title LIKE ? AND is_completed = 0"
        params = (user_email.lower(), f"%{title_query}%")
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
    
    cursor.execute(query, params)
    tasks = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tasks


def _find_reminders_by_text_db(text_query: str) -> List[dict]:
    """(Má»šI) (SYNC) Chá»‰ TÃŒM (khÃ´ng xÃ³a) cÃ¡c job trong Scheduler."""
    return rm.find_reminders_by_text(SCHEDULER, text_query)

def _find_files_by_name_db(vectorstore: Any, name_query: str) -> List[dict]:
    """
    WRAPPER: Gá»i file_manager.search_files_by_name (OPTIMIZED)
    Giá»¯ láº¡i Ä‘á»ƒ backward compatibility vá»›i code cÅ©
    """
    try:
        user_email = cl.user_session.get("user_email", "unknown")
        embeddings = cl.user_session.get("embeddings")
        llm = cl.user_session.get("llm_logic")
        
        # Gá»i module file_manager (Ä‘Ã£ tá»‘i Æ°u - nhanh hÆ¡n 5-10 láº§n)
        found_sorted = file_manager.search_files_by_name(
            vectorstore=vectorstore,
            embeddings=embeddings,
            llm=llm,
            name_query=name_query,
            user_id=user_email,
            max_results=20
        )
        
        print(f"[FileFinder] TÃ¬m tháº¥y {len(found_sorted)} file cho query: '{name_query}'")
        return found_sorted
        
    except Exception as e:
        print(f"âŒ Lá»—i _find_files_by_name_db: {e}")
        import traceback
        traceback.print_exc()
        return []



def _delete_reminder_by_text_db(text_query: str) -> int:
    """(SYNC) TÃ¬m vÃ  xÃ³a cÃ¡c job trong Scheduler khá»›p vá»›i ná»™i dung."""
    return rm.delete_reminder_by_text(SCHEDULER, text_query, remove_reminder)
def _change_user_password_sync(email: str, new_password: str) -> Tuple[bool, str]:
    """
    (SYNC) Cáº­p nháº­t máº­t kháº©u (Ä‘Ã£ bÄƒm) cho má»™t user.
    (Sá»¬A Äá»”I: Gá»i API Ä‘á»“ng bá»™ bÃªn ngoÃ i sau khi thÃ nh cÃ´ng.)
    """
    if not email or not new_password:
        return False, "âŒ Lá»—i: Email vÃ  máº­t kháº©u má»›i khÃ´ng Ä‘Æ°á»£c rá»—ng."
    
    if len(new_password) < 6:
        return False, "âŒ Lá»—i: Máº­t kháº©u má»›i pháº£i cÃ³ Ã­t nháº¥t 6 kÃ½ tá»±."
        
    conn = None # Khai bÃ¡o conn á»Ÿ ngoÃ i Ä‘á»ƒ
    
    try:
        new_hashed_pw = generate_password_hash(new_password)
        
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (new_hashed_pw, email.lower())
        )
        
        updated_rows = cursor.rowcount
        conn.commit() # Commit CSDL local
        conn.close()  # ÄÃ³ng CSDL local
        
        if updated_rows > 0:
            # --- Má»šI: CSDL local OK -> Báº¯t Ä‘áº§u gá»i API Ä‘á»“ng bá»™ ---
            print(f"[ChangePass] CSDL local Ä‘Ã£ cáº­p nháº­t cho {email}. Äang gá»i API Ä‘á»“ng bá»™...")
            
            # Gá»i hÃ m API (sync) chÃºng ta vá»«a táº¡o
            api_ok, api_status, api_text = _call_change_password_api(email.lower(), new_password)
            
            if api_ok:
                msg = f"âœ… ÄÃ£ Ä‘á»•i máº­t kháº©u cho {email} (Cáº£ local & API Sync OK)."
            else:
                msg = f"âš ï¸ ÄÃ£ Ä‘á»•i máº­t kháº©u cho {email} (Local OK), nhÆ°ng API Sync THáº¤T Báº I (Status: {api_status}, Resp: {api_text[:100]})."
            
            return True, msg
            # ----------------------------------------------------
        else:
            return False, f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y user nÃ o cÃ³ email: {email}. (ChÆ°a lÃ m gÃ¬ cáº£)."
            
    except Exception as e:
        if conn: conn.close()
        return False, f"âŒ Lá»—i CSDL nghiÃªm trá»ng khi Ä‘á»•i máº­t kháº©u: {e}"
    
    
def create_login_token(user_id: int) -> str:
    """Táº¡o, lÆ°u vÃ  tráº£ vá» má»™t token Ä‘Äƒng nháº­p 3 ngÃ y.""" # <-- Sá»­a
    conn = _get_user_db_conn()
    cursor = conn.cursor()
    token = uuid.uuid4().hex
    expiry = datetime.now() + timedelta(days=3) # <-- Sá»¬A á»ž ÄÃ‚Y
    cursor.execute(
        "UPDATE users SET login_token = ?, token_expiry = ? WHERE id = ?",
        (token, expiry, user_id)
    )
    conn.commit()
    conn.close()
    return token

def validate_login_token(token: str) -> Optional[dict]:
    """Kiá»ƒm tra token vÃ  ngÃ y háº¿t háº¡n. Tráº£ vá» user dict náº¿u há»£p lá»‡."""
    try:
        conn = _get_user_db_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE login_token = ? AND token_expiry > ?",
            (token, datetime.now())
        )
        user = cursor.fetchone()
        conn.close()
        return dict(user) if user else None
    except Exception as e:
        print(f"[Auth] Lá»—i validate_login_token: {e}")
        return None

# THAY Äá»”I: HÃ m helper sanitize (giá»¯ nguyÃªn)
def _sanitize_user_id_for_path(user_email: str) -> str:
    """Biáº¿n email thÃ nh ID an toÃ n (dÃ¹ng cho metadata)."""
    safe_name = re.sub(r"[@\.]", "_", user_email)
    return re.sub(r"[^a-zA-Z0-9_\-]", "", safe_name).lower()

# =========================================================
# ï¸ Má»šI: Quáº£n lÃ½ Checklist CÃ´ng viá»‡c (Tasks)
def _llm_filter_for_deletion(
    llm: ChatOpenAI, 
    query: str, 
    candidates: List[dict] # List of {"id": str, "doc": str}
) -> List[dict]:
    """(Má»šI) DÃ¹ng LLM (sync) Ä‘á»ƒ lá»c láº¡i káº¿t quáº£ vector search cho viá»‡c xÃ³a."""
    
    if not candidates:
        return []
        
    # 1. Táº¡o danh sÃ¡ch á»©ng viÃªn
    candidate_list_str = "\n".join([
        f"<item index='{i}'>{item['doc']}</item>" 
        for i, item in enumerate(candidates)
    ])
    
    # 2. Táº¡o prompt (Theo Ã½ cá»§a báº¡n)
    prompt = f"""Báº¡n lÃ  má»™t bá»™ lá»c thÃ´ng minh.

YÃªu cáº§u xÃ³a cá»§a ngÆ°á»i dÃ¹ng (Query): "{query}"

Danh sÃ¡ch cÃ¡c ghi chÃº á»©ng viÃªn (Context):
{candidate_list_str}

Nhiá»‡m vá»¥ cá»§a báº¡n:
1. So sÃ¡nh Query vá»›i Tá»ªNG item trong Context.
2. Chá»‰ tráº£ vá» (chÃ­nh xÃ¡c, khÃ´ng thÃªm tháº¯t) ná»™i dung cá»§a cÃ¡c item NÃ€O THá»°C Sá»° KHá»šP vá»›i Query (vá» ngá»¯ nghÄ©a, khÃ´ng phÃ¢n biá»‡t dáº¥u).
3. Náº¿u khÃ´ng cÃ³ item nÃ o khá»›p, tráº£ vá» má»™t chuá»—i rá»—ng.
4. KHÃ”NG giáº£i thÃ­ch. Chá»‰ tráº£ vá» ná»™i dung khá»›p, má»—i cÃ¡i trÃªn má»™t dÃ²ng.

VÃ­ dá»¥ 1:
Query: "mo trang web"
Context:
<item index='0'>má»Ÿ trang web https://ocrm...</item>
<item index='1'>tÃ´i thich an coc</item>

Output:
má»Ÿ trang web https://ocrm...

VÃ­ dá»¥ 2:
Query: "an coc"
Context:
<item index='0'>má»Ÿ trang web https://ocrm...</item>
<item index='1'>tÃ´i thich an coc</item>

Output:
tÃ´i thich an coc

VÃ­ dá»¥ 3:
Query: "ghi chu linh tinh"
Context:
<item index='0'>má»Ÿ trang web https://ocrm...</item>
<item index='1'>tÃ´i thich an coc</item>

Output:
(chuá»—i rá»—ng)
"""
    
    try:
        # 3. Gá»i LLM (sync)
        resp = llm.invoke(prompt)
        llm_output_text = resp.content.strip()
        
        if not llm_output_text:
            return []
            
        # 4. Lá»c láº¡i
        # Láº¥y cÃ¡c dÃ²ng mÃ  LLM tráº£ vá»
        llm_approved_docs = [line.strip() for line in llm_output_text.split('\n') if line.strip()]
        
        final_list = []
        for candidate in candidates:
            # Náº¿u ná»™i dung cá»§a á»©ng viÃªn cÃ³ trong danh sÃ¡ch LLM duyá»‡t -> giá»¯ láº¡i
            if candidate['doc'] in llm_approved_docs:
                final_list.append(candidate)
                
        print(f"[LLM Filter] ÄÃ£ lá»c {len(candidates)} -> cÃ²n {len(final_list)} (Query: '{query}')")
        return final_list
        
    except Exception as e:
        print(f"âŒ Lá»—i _llm_filter_for_deletion: {e}")
        # An toÃ n: tráº£ vá» rá»—ng náº¿u LLM lá»—i
        return []

# (DÃN HÃ€M Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 850)

def _llm_filter_for_selection(
    llm: ChatOpenAI,
    query: str,
    candidates: List[dict] # List of {"id": str, "name": str, "note": str, "metadata": dict}
) -> List[dict]:
    """(Má»šI) DÃ¹ng LLM (sync) Ä‘á»ƒ lá»c Káº¾T QUáº¢ TÃŒM KIáº¾M (cho file/áº£nh)
    dá»±a trÃªn query cá»§a user, giáº£i quyáº¿t nhiá»…u (vÃ­ dá»¥: query '2024'
    khá»›p vá»›i 'note' cá»§a file '2025').
    """
    if not candidates:
        return []
        
    # 1. Táº¡o danh sÃ¡ch á»©ng viÃªn (dÃ¹ng ID lÃ m key)
    candidate_list_str = "\n".join([
        f"<item id='{item['id']}'>TÃªn: {item['name']} | Ghi chÃº: {item['note']}</item>"
        for item in candidates
    ])
    
    # 2. Táº¡o prompt (Theo logic báº¡n yÃªu cáº§u)
    prompt = f"""Báº¡n lÃ  má»™t bá»™ lá»c thÃ´ng minh (Smart Filter).
Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  Lá»ŒC danh sÃ¡ch (Context) dá»±a trÃªn YÃªu cáº§u (Query).

YÃªu cáº§u (Query): "{query}"

Danh sÃ¡ch á»©ng viÃªn (Context):
{candidate_list_str}

QUY Táº®C Lá»ŒC:
1. Äá»c ká»¹ Query.
2. Chá»‰ giá»¯ láº¡i nhá»¯ng item nÃ o mÃ  PHáº¦N TÃŠN (Name) khá»›p vá»›i Query.
3. Bá»Ž QUA nhá»¯ng item chá»‰ khá»›p á»Ÿ PHáº¦N GHI CHÃš (Note).

VÃ Dá»¤ Ráº¤T QUAN TRá»ŒNG:
Query: "xem file 2024"
Context:
<item id='abc'>TÃªn: file ns 2024 | Ghi chÃº: luu file 2024...</item>
<item id='xyz'>TÃªn: file ns 2025 | Ghi chÃº: luu file 2024...</item>

Output (Chá»‰ tráº£ vá» ID):
abc

Query: "luu file"
Context:
<item id='abc'>TÃªn: file ns 2024 | Ghi chÃº: luu file 2024...</item>
<item id='xyz'>TÃªn: file ns 2025 | Ghi chÃº: luu file 2024...</item>

Output (Chá»‰ tráº£ vá» ID):
abc
xyz

Query: "file ns 2025"
Context:
<item id='abc'>TÃªn: file ns 2024 | Ghi chÃº: luu file 2024...</item>
<item id='xyz'>TÃªn: file ns 2025 | Ghi chÃº: luu file 2024...</item>

Output (Chá»‰ tráº£ vá» ID):
xyz

Output (Chá»‰ tráº£ vá» cÃ¡c ID, má»—i ID má»™t dÃ²ng. KHÃ”NG GIáº¢I THÃCH):
"""
    
    try:
        # 3. Gá»i LLM (sync)
        resp = llm.invoke(prompt)
        llm_output_text = resp.content.strip()
        
        if not llm_output_text:
            return []
            
        # 4. Lá»c láº¡i
        llm_approved_ids = set([line.strip() for line in llm_output_text.split('\n') if line.strip()])
        
        final_list = []
        for candidate in candidates:
            if candidate['id'] in llm_approved_ids:
                final_list.append(candidate)
                
        print(f"[LLM Filter Selection] ÄÃ£ lá»c {len(candidates)} -> cÃ²n {len(final_list)} (Query: '{query}')")
        return final_list
        
    except Exception as e:
        print(f"âŒ Lá»—i _llm_filter_for_selection: {e}")
        # An toÃ n: tráº£ vá» danh sÃ¡ch Gá»C náº¿u LLM lá»—i
        print("âš ï¸ [LLM Filter Selection] Lá»—i, tráº£ vá» danh sÃ¡ch gá»‘c (chÆ°a lá»c).")
        return candidates
    
    
    
    
def _find_notes_for_deletion(
    vectorstore: Any, 
    llm: ChatOpenAI, 
    content_query: str
) -> List[dict]:
    """
    WRAPPER: Gá»i note_manager.find_notes_by_content
    Chuyá»ƒn Ä‘á»•i format tá»« note_manager vá» format cũ để tương thích
    """
    try:
        # Lấy embeddings từ cl.user_session hoặc tạo mới
        from bge_embeddings import get_bge_embeddings  # BGE-M3 thay thế OpenAI
        embeddings_instance = cl.user_session.get("embeddings")
        if not embeddings_instance:
            embeddings_instance = get_bge_embeddings()  # BGE-M3
        
        # Gá»i note_manager (khÃ´ng dÃ¹ng cl)
        notes = note_manager.find_notes_by_content(
            vectorstore=vectorstore,
            embeddings=embeddings_instance,
            llm=llm,
            content_query=content_query,
            max_results=20
        )
        
        # DEBUG: Xem cáº¥u trÃºc cá»§a notes
        print(f"[DEBUG _find_notes_for_deletion] Found {len(notes)} notes")
        if notes:
            print(f"[DEBUG _find_notes_for_deletion] First note structure: {notes[0]}")
        
        # Chuyá»ƒn Ä‘á»•i format: {"id": ..., "content": ...} -> {"id": ..., "doc": ...}
        results = [
            {"id": note.get("id", ""), "doc": note.get("content", "")}
            for note in notes
        ]
        
        # DEBUG: Xem káº¿t quáº£ sau khi convert
        if results:
            print(f"[DEBUG _find_notes_for_deletion] First result after convert: {results[0]}")
        
        return results
        
    except Exception as e:
        print(f"âŒ Lá»—i _find_notes_for_deletion: {e}")
        traceback.print_exc()
        return []
def _add_task_to_db(
    user_email: str, 
    title: str, 
    description: Optional[str], # <-- THÃŠM VÃ€O
    due_date: datetime, 
    recurrence_rule: Optional[str],
    scheduler_job_id: Optional[str]
) -> int:
    """(SYNC) ThÃªm má»™t cÃ´ng viá»‡c má»›i vÃ o CSDL vÃ  tráº£ vá» ID cá»§a nÃ³."""
    conn = _get_user_db_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO user_tasks 
        (user_email, title, description, due_date, recurrence_rule, scheduler_job_id, is_completed)
        VALUES (?, ?, ?, ?, ?, ?, 0)
        """,
        (user_email.lower(), title, description, due_date, recurrence_rule, scheduler_job_id) # <-- THÃŠM VÃ€O
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    print(f"[TaskDB] ÄÃ£ lÆ°u Task ID: {new_id} cho {user_email}")
    return new_id

def _mark_task_complete_db(task_id: int, user_email: str) -> bool:
    """(SYNC) ÄÃ¡nh dáº¥u má»™t cÃ´ng viá»‡c lÃ  Ä‘Ã£ hoÃ n thÃ nh."""
    conn = _get_user_db_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. Láº¥y thÃ´ng tin job_id trÆ°á»›c khi xÃ³a
    cursor.execute("SELECT scheduler_job_id FROM user_tasks WHERE id = ? AND user_email = ?", (task_id, user_email.lower()))
    task = cursor.fetchone()
    
    if task and task['scheduler_job_id']:
        # 2. Há»§y lá»‹ch push trong Scheduler
        try:
            if SCHEDULER:
                SCHEDULER.remove_job(task['scheduler_job_id'])
            print(f"[TaskDB] ÄÃ£ há»§y Job Scheduler: {task['scheduler_job_id']}")
        except Exception as e:
            print(f"[TaskDB] Lá»—i khi há»§y job {task['scheduler_job_id']}: {e} (CÃ³ thá»ƒ job Ä‘Ã£ cháº¡y)")

    # 3. ÄÃ¡nh dáº¥u hoÃ n thÃ nh trong CSDL
    cursor.execute(
        "UPDATE user_tasks SET is_completed = 1, scheduler_job_id = NULL WHERE id = ? AND user_email = ?",
        (task_id, user_email.lower())
    )
    updated_rows = cursor.rowcount
    conn.commit()
    conn.close()
    
    print(f"[TaskDB] ÄÃ£ Ä‘Ã¡nh dáº¥u hoÃ n thÃ nh Task ID: {task_id}")
    return updated_rows > 0
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 730)
def _get_tasks_from_db(
    user_email: str, 
    status: str = "uncompleted",
    start_date: Optional[datetime] = None, 
    end_date: Optional[datetime] = None   
) -> List[dict]:
    """
    (Sá»¬A Lá»–I V94 - Sáº®P Xáº¾P THEO NGÃ€Y Táº O)
    Láº¥y danh sÃ¡ch cÃ´ng viá»‡c.
    status: 'uncompleted', 'completed', 'all'
    """
    conn = _get_user_db_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # (Báº£ng 'user_tasks' Ä‘Ã£ cÃ³ 'created_at' (dÃ²ng 403))
    base_query = "SELECT id, title, description, due_date, recurrence_rule, is_completed, created_at FROM user_tasks WHERE user_email = ?"
    params = [user_email.lower()]
    
    if status == "uncompleted":
        base_query += " AND is_completed = 0"
    elif status == "completed":
        base_query += " AND is_completed = 1"
    
    if start_date:
        base_query += " AND due_date >= ?"
        params.append(start_date)
        
    if end_date:
        safe_end_date = end_date.replace(hour=23, minute=59, second=59)
        base_query += " AND due_date <= ?" 
        params.append(safe_end_date)
        
    # --- ðŸš€ Sá»¬A Lá»–I V94 (Sáº®P Xáº¾P THEO YÃŠU Cáº¦U Cá»¦A Báº N) ðŸš€ ---
    if status == "uncompleted":
        # CHÆ¯A HOÃ€N THÃ€NH: Sáº¯p xáº¿p theo Háº N CHÃ“T (CÅ© nháº¥t lÃªn Ä‘áº§u)
        base_query += " ORDER BY due_date ASC"
    else:
        # ÄÃƒ HOÃ€N THÃ€NH (hoáº·c ALL): Sáº¯p xáº¿p theo NGÃ€Y Táº O (Má»›i nháº¥t lÃªn Ä‘áº§u)
        base_query += " ORDER BY created_at DESC"
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V94 ðŸš€ ---
        
    cursor.execute(base_query, params)
    tasks = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tasks

def _get_task_status_db(task_id: int) -> bool:
    """(Má»šI) (SYNC) Kiá»ƒm tra xem task Ä‘Ã£ hoÃ n thÃ nh chÆ°a. 
    Tráº£ vá» True = HoÃ n thÃ nh, False = ChÆ°a hoÃ n thÃ nh.
    """
    conn = None
    try:
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT is_completed FROM user_tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            # row[0] lÃ  0 (chÆ°a hoÃ n thÃ nh) hoáº·c 1 (Ä‘Ã£ hoÃ n thÃ nh)
            return row[0] == 1 
            
        # Náº¿u khÃ´ng tÃ¬m tháº¥y task (vÃ­ dá»¥: Ä‘Ã£ bá»‹ xÃ³a),
        # coi nhÆ° "hoÃ n thÃ nh" Ä‘á»ƒ dá»«ng vÃ²ng láº·p
        return True 
        
    except Exception as e:
        print(f"âŒ Lá»—i _get_task_status_db (ID: {task_id}): {e}")
        if conn: conn.close()
        return True # An toÃ n: Lá»—i CSDL -> dá»«ng vÃ²ng láº·p
    
    
# (DÃ¡n hÃ m má»›i nÃ y vÃ o khoáº£ng dÃ²ng 472)
def _delete_task_db(user_email: str, vectorstore: Any, query: str) -> int:
    """(SYNC) TÃ¬m vÃ  xÃ³a task dá»±a trÃªn query (ID hoáº·c ná»™i dung)."""
    conn = _get_user_db_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    deleted_count = 0
    
    # 1. TÃ¬m theo ID
    task_id_match = re.search(r"\b\d+\b", query)
    if task_id_match:
        task_id = int(task_id_match.group(0))
        # XÃ³a theo ID (sáº½ tá»± há»§y job)
        if _delete_task_db_by_id(task_id, user_email):
            deleted_count += 1

    # 2. TÃ¬m theo Ná»™i dung (chá»‰ náº¿u chÆ°a xÃ³a Ä‘Æ°á»£c gÃ¬)
    if deleted_count == 0:
        # TÆ°Æ¡ng tá»± nhÆ° _delete_task_by_title_db cÅ©
        title_query = query
        query_sql = "SELECT id FROM user_tasks WHERE user_email = ? AND title LIKE ? AND is_completed = 0"
        params = (user_email.lower(), f"%{title_query}%")
        
        cursor.execute(query_sql, params)
        tasks_to_delete = cursor.fetchall()
        
        for task in tasks_to_delete:
            if _delete_task_db_by_id(task['id'], user_email):
                deleted_count += 1
                
    conn.close()
    return deleted_count
def remove_job_by_id_or_content(scheduler: AsyncIOScheduler, vectorstore: Any, query: str) -> int:
    """(SYNC) TÃ¬m vÃ  xÃ³a job/reminder dá»±a trÃªn ID hoáº·c ná»™i dung."""
    if not SCHEDULER: return 0
    
    deleted_count = 0
    jobs_to_remove = []
    
    # 1. TÃ¬m theo ID job
    try:
        if SCHEDULER.get_job(query.strip()):
            jobs_to_remove.append(SCHEDULER.get_job(query.strip()))
    except Exception:
        pass # ID khÃ´ng khá»›p

    # 2. TÃ¬m theo ná»™i dung nháº¯c
    query_low = query.lower().strip()
    for job in SCHEDULER.get_jobs():
        if job.id and job.id.startswith("reminder-"):
            try:
                job_text = job.args[1]
                if query_low in job_text.lower():
                    jobs_to_remove.append(job)
            except (IndexError, TypeError):
                continue
    
    # 3. XÃ³a cÃ¡c job vÃ  dá»n dáº¹p vectorstore
    job_ids_removed = set()
    for job in jobs_to_remove:
        if job.id not in job_ids_removed:
            try:
                # 3a. Há»§y khá»i Scheduler
                SCHEDULER.remove_job(job.id)
                job_ids_removed.add(job.id)
                deleted_count += 1
                
                # 3b. XÃ³a khá»i Vectorstore (dá»±a trÃªn job_id)
                regex_pattern = f"job_id={job.id}"
                
                # (Sá»¬A Lá»–I: Cáº§n dÃ¹ng query Ä‘á»ƒ tÃ¬m doc_id trong vectorstore)
                def _get_doc_ids_sync():
                     return _vectorstore_get(vectorstore, where_document={"$contains": regex_pattern})

                existing_docs = _get_doc_ids_sync()
                ids_to_delete = decode_utf8_safe(existing_docs.get("ids", []))
                
                if ids_to_delete:
                    _vectorstore_delete(vectorstore, ids=ids_to_delete)
                    print(f"[RemDB] ÄÃ£ dá»n dáº¹p vectorstore cho job: {job.id}")
            except Exception as e:
                print(f"[RemDB] Lá»—i khi xÃ³a job {job.id}: {e}")
                
    return deleted_count

# --- HÃ€M CÅ¨ ÄÃƒ Sá»¬A ---
def _delete_task_db_by_id(task_id: int, user_email: str) -> bool:
    """(SYNC) XÃ³a má»™t cÃ´ng viá»‡c (vÃ  há»§y lá»‹ch job) khá»i CSDL. (DÃ¹ng cho hÃ m má»›i)."""
    conn = _get_user_db_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. Láº¥y thÃ´ng tin job_id trÆ°á»›c khi xÃ³a
    cursor.execute("SELECT scheduler_job_id FROM user_tasks WHERE id = ? AND user_email = ?", (task_id, user_email.lower()))
    task = cursor.fetchone()
    
    if task and task['scheduler_job_id']:
        # 2. Há»§y lá»‹ch push trong Scheduler
        try:
            if SCHEDULER:
                SCHEDULER.remove_job(task['scheduler_job_id'])
            print(f"[TaskDB] ÄÃ£ há»§y Job Scheduler (khi xÃ³a): {task['scheduler_job_id']}")
        except Exception as e:
            print(f"[TaskDB] Lá»—i khi há»§y job {task['scheduler_job_id']}: {e} (CÃ³ thá»ƒ job Ä‘Ã£ cháº¡y)")

    # 3. XÃ³a vÄ©nh viá»…n khá»i CSDL
    cursor.execute(
        "DELETE FROM user_tasks WHERE id = ? AND user_email = ?",
        (task_id, user_email.lower())
    )
    deleted_rows = cursor.rowcount
    conn.commit()
    conn.close()
    
    print(f"[TaskDB] ÄÃ£ XÃ“A vÄ©nh viá»…n Task ID: {task_id}")
    return deleted_rows > 0

# =========================================================
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 778)
async def ui_show_uncompleted_tasks(
    start_date: Optional[datetime] = None, # <-- Má»šI
    end_date: Optional[datetime] = None,   # <-- Má»šI
    filter_title: str = ""                 # <-- Má»šI
):
    """(Sá»¬A Lá»–I) Hiá»ƒn thá»‹ cÃ´ng viá»‡c (lá»c theo ngÃ y/tiÃªu Ä‘á»)."""
    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_id_str.").send()
        return

    # Sá»­a: Gá»i hÃ m CSDL vá»›i filters
    tasks = await asyncio.to_thread(
        _get_tasks_from_db, 
        user_id_str, 
        status="uncompleted",
        start_date=start_date,
        end_date=end_date
    )
    
    # (Má»šI) XÃ¢y dá»±ng tiÃªu Ä‘á»
    if filter_title:
        title = f"ðŸ“ **{len(tasks)} cÃ´ng viá»‡c chÆ°a hoÃ n thÃ nh (cho '{filter_title}'):**"
    else:
         title = f"ðŸ“ **Danh sÃ¡ch {len(tasks)} cÃ´ng viá»‡c (ChÆ°a hoÃ n thÃ nh):**"

    if not tasks:
        if filter_title:
            await cl.Message(content=f"ðŸŽ‰ Báº¡n khÃ´ng cÃ³ cÃ´ng viá»‡c nÃ o chÆ°a hoÃ n thÃ nh (cho '{filter_title}')!").send()
        else:
            await cl.Message(content="ðŸŽ‰ Báº¡n khÃ´ng cÃ³ cÃ´ng viá»‡c nÃ o chÆ°a hoÃ n thÃ nh!").send()
        return

    await cl.Message(content=title).send() # <-- Sá»¬A: DÃ¹ng title
    
    for task in tasks:
        due_date_str = task['due_date']
        try:
            due_date_dt = dtparser.parse(due_date_str)
            due_date_str = _fmt_dt(due_date_dt)
        except Exception:
            pass
            
        description = task.get('description')
        desc_str = f" - *{description}*" if description else ""
        
        msg_content = f"**{task['title']}** (Háº¡n: `{due_date_str}`){desc_str}"
        msg = cl.Message(content=msg_content)

        # --- NÃ‚NG Cáº¤P NÃšT Báº¤M ---
        actions = [
            cl.Action(
                name="complete_task", 
                payload={"task_id": task["id"], "message_id": msg.id},
                label="âœ… HoÃ n thÃ nh"
            ),
            cl.Action(
                name="delete_task", # <-- THÃŠM NÃšT XÃ“A
                payload={"task_id": task["id"], "message_id": msg.id},
                label="ðŸ—‘ï¸ XÃ³a"
            )
        ]
        # --- Káº¾T THÃšC NÃ‚NG Cáº¤P ---
        
        msg.actions = actions
        await msg.send()
# (DÃ¡n hÃ m Má»šI nÃ y vÃ o khoáº£ng dÃ²ng 2440)
async def ui_show_completed_tasks():
    """(Má»šI) Hiá»ƒn thá»‹ táº¥t cáº£ cÃ´ng viá»‡c ÄÃƒ HOÃ€N THÃ€NH."""
    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_id_str.").send()
        return

    # Sá»­a: Gá»i hÃ m CSDL vá»›i status='completed'
    tasks = await asyncio.to_thread(_get_tasks_from_db, user_id_str, status="completed")
    
    if not tasks:
        await cl.Message(content="ðŸ“­ Báº¡n chÆ°a hoÃ n thÃ nh cÃ´ng viá»‡c nÃ o.").send()
        return

    await cl.Message(content=f"âœ… **Danh sÃ¡ch {len(tasks)} cÃ´ng viá»‡c Ä‘Ã£ hoÃ n thÃ nh:**").send()
    
    for task in tasks:
        due_date_str = task['due_date']
        try:
            due_date_dt = dtparser.parse(due_date_str)
            due_date_str = _fmt_dt(due_date_dt)
        except Exception:
            pass
            
        description = task.get('description')
        desc_str = f" - *{description}*" if description else ""
        
        # Sá»­a: Hiá»ƒn thá»‹ khÃ¡c (khÃ´ng cÃ³ Háº¡n chÃ³t, thÃªm [XONG])
        msg_content = f"**[XONG] {task['title']}**{desc_str}"
        msg = cl.Message(content=msg_content)

        # --- NÃ‚NG Cáº¤P NÃšT Báº¤M ---
        actions = [
            cl.Action(
                name="delete_task", # <-- CHá»ˆ CÃ“ NÃšT XÃ“A
                payload={"task_id": task["id"], "message_id": msg.id},
                label="ðŸ—‘ï¸ XÃ³a"
            )
        ]
        # --- Káº¾T THÃšC NÃ‚NG Cáº¤P ---
        
        msg.actions = actions
        await msg.send()
# (DÃ¡n hÃ m Má»šI nÃ y vÃ o khoáº£ng dÃ²ng 2465)
# --- CÃ¡c action callbacks khÃ¡c (khÃ´ng dÃ¹ng cho task ná»¯a, task dÃ¹ng CustomElement) ---




# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 865)
def _push_task_notification_impl(
    internal_session_id: str, 
    task_title: str, 
    task_id: int, 
    repeat_min: Optional[int] # <-- NHáº¬N THAM Sá» Má»šI
):
    """
    (Sá»¬A Lá»–I V90) (SYNC) 
    HÃ m nÃ y Ä‘Æ°á»£c Scheduler gá»i Ä‘á»ƒ push thÃ´ng bÃ¡o Task.
    1. Kiá»ƒm tra CSDL xem task_id Ä‘Ã£ hoÃ n thÃ nh chÆ°a.
    2. Náº¿u CHÆ¯A:
       a. Push thÃ´ng bÃ¡o.
       b. Náº¿u cÃ³ repeat_min, lÃªn lá»‹ch Gá»ŒI Láº I CHÃNH HÃ€M NÃ€Y 
          sau 'repeat_min' phÃºt.
    3. Náº¿u Rá»’I: Dá»«ng vÃ²ng láº·p (khÃ´ng lÃ m gÃ¬ cáº£).
    """
    print(f"[TaskPush] Äang kiá»ƒm tra Task ID: {task_id} ({task_title})")
    
    # 1. (Má»šI) Kiá»ƒm tra CSDL
    # (HÃ m _get_task_status_db Ä‘Ã£ Ä‘Æ°á»£c thÃªm á»Ÿ BÆ°á»›c 1)
    is_completed = _get_task_status_db(task_id)
    
    if is_completed:
        print(f"[TaskPush] Task ID: {task_id} Ä‘Ã£ hoÃ n thÃ nh. Dá»«ng vÃ²ng láº·p nháº¯c láº¡i.")
        return # Dá»«ng
        
    # 2. (CHÆ¯A HOÃ€N THÃ€NH) Push thÃ´ng bÃ¡o
    print(f"[TaskPush] Task ID: {task_id} CHÆ¯A hoÃ n thÃ nh. Äang Push...")
    _do_push(internal_session_id, f"Äáº¿n háº¡n cÃ´ng viá»‡c: {task_title}")
    
    # 2.5. Gá»­i FCM notification cho task
    try:
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT fcm_token FROM fcm_tokens WHERE user_email = (SELECT user_email FROM tasks WHERE id = ?)", (task_id,))
        tokens = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        if tokens:
            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title="â° Äáº¿n háº¡n cÃ´ng viá»‡c",
                    body=task_title[:100]
                ),
                data={
                    "type": "task",
                    "task_id": str(task_id),
                    "title": task_title
                },
                tokens=tokens
            )
            response = messaging.send_multicast(message)
            print(f"[TaskPush] ðŸ”¥ FCM sent: {response.success_count}/{len(tokens)} success")
    except Exception as e:
        print(f"[TaskPush] âš ï¸ FCM error: {e}")
    
    # 3. (Má»šI) LÃªn lá»‹ch kiá»ƒm tra láº·p láº¡i (náº¿u cÃ³) - CHá»ˆ Táº O 1 JOB CHO Láº¦N TIáº¾P THEO
    if repeat_min and repeat_min > 0:
        if not SCHEDULER:
            print("[TaskPush] Lá»—i: KhÃ´ng tÃ¬m tháº¥y SCHEDULER Ä‘á»ƒ láº·p láº¡i.")
            return
            
        try:
            # Láº¥y recurrence_rule Ä‘á»ƒ check COUNT
            conn = get_task_db_conn()
            cursor = conn.cursor()
            cursor.execute("SELECT recurrence_rule FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            conn.close()
            
            if not row or not row[0]:
                print(f"[TaskPush] Task #{task_id} khÃ´ng cÃ³ recurrence_rule, dá»«ng láº·p.")
                return
            
            recurrence_rule = row[0]
            
            # Parse COUNT tá»« rule (format: "FREQ=DAILY;INTERVAL=1;COUNT=5")
            max_count = None
            current_count = 0
            
            if 'COUNT=' in recurrence_rule.upper():
                try:
                    count_part = [p for p in recurrence_rule.split(';') if 'COUNT=' in p.upper()][0]
                    max_count = int(count_part.split('=')[1])
                except:
                    pass
            
            # Láº¥y sá»‘ láº§n Ä‘Ã£ láº·p tá»« database (hoáº·c táº¡o báº£ng tracking)
            conn = _get_user_db_conn()
            cursor = conn.cursor()
            
            # Táº¡o báº£ng tracking náº¿u chÆ°a cÃ³
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS task_repeat_count (
                    task_id INTEGER PRIMARY KEY,
                    repeat_count INTEGER DEFAULT 0,
                    last_push_at DATETIME
                )
            """)
            
            # Láº¥y count hiá»‡n táº¡i
            cursor.execute("SELECT repeat_count FROM task_repeat_count WHERE task_id = ?", (task_id,))
            count_row = cursor.fetchone()
            
            if count_row:
                current_count = count_row[0] + 1
                cursor.execute("UPDATE task_repeat_count SET repeat_count = ?, last_push_at = ? WHERE task_id = ?",
                             (current_count, datetime.now(VN_TZ).isoformat(), task_id))
            else:
                current_count = 1
                cursor.execute("INSERT INTO task_repeat_count (task_id, repeat_count, last_push_at) VALUES (?, ?, ?)",
                             (task_id, current_count, datetime.now(VN_TZ).isoformat()))
            
            conn.commit()
            conn.close()
            
            # Kiá»ƒm tra xem Ä‘Ã£ Ä‘áº¡t COUNT chÆ°a
            if max_count and current_count >= max_count:
                print(f"[TaskPush] Task #{task_id} Ä‘Ã£ láº·p {current_count}/{max_count} láº§n. Dá»ªNG láº·p láº¡i.")
                return
            
            # Táº¡o job CHá»ˆ cho láº§n tiáº¿p theo (khÃ´ng táº¡o hÃ ng loáº¡t)
            next_run_dt = datetime.now(VN_TZ) + timedelta(minutes=repeat_min)
            new_job_id = f"taskpush-check-{task_id}-{uuid.uuid4().hex[:6]}"
            
            count_info = f" ({current_count}/{max_count})" if max_count else f" (láº§n {current_count})"
            print(f"[TaskPush] LÃªn lá»‹ch láº§n tiáº¿p theo cho Task #{task_id} sau {repeat_min}p{count_info} (Job: {new_job_id})")
            
            # LÃªn lá»‹ch gá»i láº¡i CHÃNH NÃ“ (CHá»ˆ 1 job cho láº§n sau)
            SCHEDULER.add_job(
                _push_task_notification, 
                trigger=DateTrigger(run_date=next_run_dt, timezone=VN_TZ),
                id=new_job_id,
                # Truyá»n láº¡i táº¥t cáº£ tham sá»‘
                args=[internal_session_id, task_title, task_id, repeat_min], 
                replace_existing=False,
                misfire_grace_time=60
            )
        except Exception as e_sched:
            print(f"âŒ Lá»—i khi lÃªn lá»‹ch láº·p láº¡i cho Task {task_id}: {e_sched}")
# =========================================================
# =========================================================
# ðŸ“‡ Má»šI: Quáº£n lÃ½ Tá»« Ä‘iá»ƒn Fact (Fact Dictionary)
# =========================================================
# (DÃN HÃ€M NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 1078, 
#  NGAY TRÆ¯á»šC HÃ€M get_user_fact_dict_path)

def _timestamp() -> str:
    return datetime.now().strftime('%Y%m%d-%H%M%S')


# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1085)
def load_user_fact_dict(user_id_str: str) -> dict:
    """Táº£i tá»« Ä‘iá»ƒn fact cá»§a user tá»« file JSON.
    (Sá»¬A Lá»–I: Di dá»i file há»ng Ä‘á»ƒ trÃ¡nh bá»‹ ghi Ä‘Ã¨ máº¥t dá»¯ liá»‡u).
    """
    path = get_user_fact_dict_path(user_id_str)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"âš ï¸ Lá»—i Ä‘á»c fact dict {user_id_str}: {e}")
            
            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (CHá»NG Máº¤T Dá»® LIá»†U) ðŸš€ ---
            # Di dá»i file há»ng Ä‘á»ƒ trÃ¡nh bá»‹ ghi Ä‘Ã¨ máº¥t
            try:
                # (ChÃºng ta Ä‘Ã£ dá»i hÃ m _timestamp lÃªn trÆ°á»›c)
                bad_file_path = f"{path}.{_timestamp()}.corrupted"
                os.rename(path, bad_file_path)
                print(f"âœ… ÄÃ£ di dá»i file há»ng sang: {bad_file_path}")
            except Exception as e_rename:
                print(f"âŒ KhÃ´ng thá»ƒ di dá»i file há»ng: {e_rename}")
            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
            
    return {} # Tráº£ vá» dict rá»—ng náº¿u lá»—i hoáº·c khÃ´ng tá»“n táº¡i

def save_user_fact_dict(user_id_str: str, data: dict):
    """LÆ°u tá»« Ä‘iá»ƒn fact cá»§a user vÃ o file JSON."""
    path = get_user_fact_dict_path(user_id_str)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"âš ï¸ Lá»—i lÆ°u fact dict {user_id_str}: {e}")
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1106)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1106)
async def call_llm_to_classify(
    llm: ChatOpenAI, 
    question: str, 
    fact_map: dict # <-- Sá»¬A: Nháº­n toÃ n bá»™ fact_map
) -> Tuple[str, str, str]:
    """
    (Sá»¬A Lá»–I V88 - THEO YÃŠU Cáº¦U Cá»¦A USER + V105 CACHE)
    1. Nháº­n toÃ n bá»™ 'fact_map' lÃ m context.
    2. YÃªu cáº§u GPT Æ¯U TIÃŠN TÃI Sá»¬ Dá»¤NG 'Key'/'Label' Ä‘Ã£ cÃ³ 
       thay vÃ¬ "táº¡o" (invent) key má»›i.
    3. (V105) Cache káº¿t quáº£ Ä‘á»ƒ trÃ¡nh gá»i GPT nhiá»u láº§n
    """
    
    # --- ðŸš€ V105: CACHE CHECK ðŸš€ ---
    global _CLASSIFY_CACHE
    import time
    import hashlib
    
    # Táº¡o cache key tá»« question (hash Ä‘á»ƒ trÃ¡nh key quÃ¡ dÃ i)
    cache_key = hashlib.md5(question.lower().strip().encode('utf-8')).hexdigest()
    now = time.time()
    
    # Kiá»ƒm tra cache
    if cache_key in _CLASSIFY_CACHE:
        cached_data, cached_time = _CLASSIFY_CACHE[cache_key]
        if (now - cached_time) < _CLASSIFY_CACHE_TIMEOUT:
            fact_key, fact_label, core_query = cached_data
            print(f"[call_llm_to_classify] âš¡ CACHE HIT! Query: '{question[:50]}...' -> Key: '{fact_key}' (skip GPT)")
            return fact_key, fact_label, core_query
        else:
            # Cache háº¿t háº¡n
            print(f"[call_llm_to_classify] â° Cache expired ({now - cached_time:.0f}s), gá»i láº¡i GPT")
    
    # --- ðŸš€ BÆ¯á»šC 1: XÃ‚Y Dá»°NG CONTEXT Tá»ª FACT_MAP ðŸš€ ---
    existing_facts_str = "Context (Fact) hiá»‡n táº¡i:\n(KhÃ´ng cÃ³)"
    try:
        if fact_map and isinstance(fact_map, dict):
            existing_facts_list = []
            seen_keys = set()
            
            # Chá»‰ láº¥y cÃ¡c key/label duy nháº¥t
            for data in fact_map.values():
                if isinstance(data, dict):
                    key = data.get("key")
                    label = data.get("label")
                    if key and key not in seen_keys:
                        existing_facts_list.append(f"- Key: {key} (Label: {label})")
                        seen_keys.add(key)
                elif isinstance(data, str) and data not in seen_keys:
                    # Fallback cho cache cÅ© (chá»‰ lÆ°u string)
                    label = data.replace("_", " ").title()
                    existing_facts_list.append(f"- Key: {data} (Label: {label})")
                    seen_keys.add(data)
            
            if existing_facts_list:
                existing_facts_str = "Context (Fact) hiá»‡n táº¡i:\n" + "\n".join(sorted(existing_facts_list))
    except Exception as e_parse:
        print(f"âš ï¸ Lá»—i parse fact_map (V88): {e_parse}")
        existing_facts_str = "Context (Fact) hiá»‡n táº¡i:\n(Lá»—i parse)"
        
    # --- ðŸš€ BÆ¯á»šC 2: Táº O PROMPT V88 (THEO Ã Báº N) ðŸš€ ---
    prompt_text = f"""
    Báº¡n lÃ  má»™t chuyÃªn gia PhÃ¢n tÃ­ch Query (Classifier).
    
    Query: "{question}"

    {existing_facts_str}

    NHIá»†M Vá»¤:
    1. Äá»c ká»¹ Query vÃ  Context (Fact) hiá»‡n táº¡i.
    2. Æ¯U TIÃŠN 1 (TÃ¡i sá»­ dá»¥ng): Náº¿u Query cÃ³ váº» thuá»™c vá» má»™t "Fact" Ä‘Ã£ cÃ³ trong Context, hÃ£y TÃI Sá»¬ Dá»¤NG 'Key' vÃ  'Label' cá»§a nÃ³.
    3. Æ¯U TIÃŠN 2 (Táº¡o má»›i): Náº¿u Query khÃ´ng khá»›p vá»›i Context, hÃ£y Táº O Má»šI má»™t 'Key' vÃ  'Label' há»£p lÃ½.
    4. TrÃ­ch xuáº¥t 'core_query_term' (tá»« khÃ³a tÃ¬m kiáº¿m chÃ­nh, Ä‘Ã£ loáº¡i bá» hÃ nh Ä‘á»™ng vÃ  danh má»¥c).

    QUY Táº®C TRáº¢ Vá»€:
    - Äá»‹nh dáº¡ng: `fact_key | Label Tiáº¿ng Viá»‡t | core_query_term`
    - KHÃ”NG GIáº¢I THÃCH.

    VÃ Dá»¤ TÃI Sá»¬ Dá»¤NG (Ráº¤T QUAN TRá»ŒNG):
    Query: "xem áº£nh phan thiet"
    Context (Fact) hiá»‡n táº¡i:
    - Key: du_lich (Label: Du Lá»‹ch)
    - Key: cong_viec (Label: CÃ´ng Viá»‡c)
    (GPT sáº½ tháº¥y 'phan thiet' liÃªn quan Ä‘áº¿n 'du_lich')
    Output: du_lich | Du Lá»‹ch | anh phan thiet

    VÃ Dá»¤ Táº O Má»šI:
    Query: "pass server cá»§a tÃ´i"
    Context (Fact) hiá»‡n táº¡i:
    - Key: du_lich (Label: Du Lá»‹ch)
    (GPT tháº¥y khÃ´ng liÃªn quan)
    Output: server_thong_tin | Server ThÃ´ng Tin | pass server
    
    VÃ Dá»¤ Lá»ŒC (CHUNG):
    Query: "xem file trong cong viec"
    Context (Fact) hiá»‡n táº¡i:
    - Key: du_lich (Label: Du Lá»‹ch)
    - Key: cong_viec (Label: CÃ´ng Viá»‡c)
    (GPT tháº¥y 'cong viec' khá»›p Context)
    Output: cong_viec | CÃ´ng Viá»‡c | ALL

    Output (key | label | core_query_term):
    """
    # --- ðŸš€ Káº¾T THÃšC PROMPT V88 ðŸš€ ---
    
    try:
        resp = await llm.ainvoke(prompt_text)
        raw_output = resp.content.strip().strip("`'\"")
        
        fact_key = "general"
        fact_label = "General"
        core_query_term = question
        
        if "|" in raw_output:
            parts = raw_output.split("|")
            
            if len(parts) >= 3:
                key_part = parts[0].strip().replace(" ", "_")
                label_part = parts[1].strip()
                name_part = parts[2].strip()
                
                if key_part: fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
                if label_part: fact_label = label_part
                if name_part: core_query_term = name_part
                
            elif len(parts) == 2:
                key_part = parts[0].strip().replace(" ", "_")
                label_part = parts[1].strip()
                
                if key_part: fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
                if label_part: fact_label = label_part
                core_query_term = "ALL" 
        else:
            key_part = raw_output.replace(" ", "_")
            fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
            fact_label = fact_key
            core_query_term = "ALL" 
            
        if not fact_key: fact_key = "general"
        if not fact_label: fact_label = "General"
        if not core_query_term: core_query_term = question
        
        # --- ðŸš€ V105: LÆ¯U VÃ€O CACHE ðŸš€ ---
        _CLASSIFY_CACHE[cache_key] = ((fact_key, fact_label, core_query_term), now)
        print(f"[call_llm_to_classify] ðŸ’¾ Saved to cache: '{question[:50]}...' -> '{fact_key}'")
        
        # (Sá»¬A Lá»–I V88)
        print(f"[call_llm_to_classify] (Prompt V88) Query: '{question}' -> Key: '{fact_key}' | Label: '{fact_label}' | CoreQuery: '{core_query_term}'")
        return fact_key, fact_label, core_query_term
        
    except Exception as e:
        # (Sá»¬A Lá»–I V88)
        print(f"âŒ Lá»—i call_llm_to_classify (V88): {e}")
        return "general", "General", question
    
    
    
    
# ðŸ§  LangChain + OpenAI + Vector (Äã sửa đổi)
# =========================================================
# 🚀 EMBEDDINGS OPTIMIZATION 🚀
# Fix: Tránh PyTorch circular import bằng cách dùng OpenAI với cache

print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí
# ðŸš€ PostgreSQL Initialization with pgvector extension
print("ðŸ”Œ [PostgreSQL] Kiá»ƒm tra káº¿t ná»‘i PostgreSQL...")
try:
    init_connection_pool(min_conn=2, max_conn=20)
    if test_connection():
        print("âœ… [PostgreSQL] Káº¿t ná»‘i thÃ nh cÃ´ng")
        print("âœ… [PostgreSQL] Sá»­ dá»¥ng pgvector extension cho vector search")
    else:
        print("âŒ [PostgreSQL] KhÃ´ng thá»ƒ káº¿t ná»‘i")
        raise ConnectionError("PostgreSQL connection failed")
except Exception as e:
    print(f"âŒ [PostgreSQL] Lá»—i khá»Ÿi táº¡o: {e}")
    raise  # KhÃ´ng fallback, báº¯t buá»™c fix PostgreSQL
def get_shared_vectorstore_retriever() -> Tuple[Any, Any]:
    """
    (Má»šI - 1 DB CHUNG - PostgreSQL Native)
    Khá»Ÿi táº¡o Vectorstore CHUNG cho Táº¤T Cáº¢ user.
    Filter theo metadata['user_id'] khi query.
    """
    global _SHARED_VECTORSTORE, _SHARED_RETRIEVER, embeddings
    
    # Náº¿u Ä‘Ã£ khá»Ÿi táº¡o rá»“i -> tráº£ vá» cache
    if _SHARED_VECTORSTORE is not None and _SHARED_RETRIEVER is not None:
        return _SHARED_VECTORSTORE, _SHARED_RETRIEVER
    
    if embeddings is None:
        raise ValueError("Lá»—i: Embeddings chÆ°a Ä‘Æ°á»£c khá»Ÿi táº¡o (OPENAI_API_KEY cÃ³ thá»ƒ bá»‹ thiáº¿u).")
    
    try:
        # ðŸš€ Khá»Ÿi táº¡o PostgreSQL Native VectorStore (KHÃ”NG Cáº¦N pgvector extension)
        connection_string = get_postgres_connection_string()
        
        _SHARED_VECTORSTORE = PGVector(
            connection=connection_string,
            embeddings=embeddings,
            collection_name=_PGVECTOR_COLLECTION_NAME,
            use_jsonb=True,  # Sá»­ dá»¥ng JSONB cho metadata (tá»‘i Æ°u query)
        )
        
        # Retriever khÃ´ng filter (sáº½ filter sau khi query)
        _SHARED_RETRIEVER = _SHARED_VECTORSTORE.as_retriever(search_kwargs={"k": 100})
        
        print(f"âœ… [PostgreSQL] Shared VectorStore Ä‘Ã£ sáºµn sÃ ng (Native collection: {_PGVECTOR_COLLECTION_NAME})")
        return _SHARED_VECTORSTORE, _SHARED_RETRIEVER
        
    except Exception as e:
        print(f"âŒ [PostgreSQL] Lá»—i khá»Ÿi táº¡o: {e}")
        print("âš ï¸  Fallback sang ChromaDB (SQLite)...")
        
        # Fallback to ChromaDB
        _SHARED_VECTORSTORE = Chroma(
            persist_directory=SHARED_VECTOR_DB_DIR,
            embedding_function=embeddings,
            collection_name="shared_memory"  # Collection chung
        )
        
        _SHARED_RETRIEVER = _SHARED_VECTORSTORE.as_retriever(search_kwargs={"k": 100})
        
        print(f"âœ… [ChromaDB] Shared VectorStore Ä‘Ã£ sáºµn sÃ ng táº¡i {SHARED_VECTOR_DB_DIR} (Fallback mode)")
        return _SHARED_VECTORSTORE, _SHARED_RETRIEVER


# ---------------------------------------------------------

print("ðŸ¤– [Global Setup] Khá»Ÿi táº¡o mÃ´i trÆ°á»ng...")

# =========================================================
# ðŸ’¬ Quáº£n lÃ½ nhiá»u há»™i thoáº¡i (lÆ°u file) - (ÄÃ£ sá»­a Ä‘á»•i)
# =========================================================
def get_user_sessions_dir(user_id_str: str) -> str:
    """Láº¥y Ä‘Æ°á»ng dáº«n thÆ° má»¥c session cá»§a user (vÃ  táº¡o náº¿u chÆ°a cÃ³)."""
    normalized_id = _normalize_user_id(user_id_str)
    safe_user_dir = _sanitize_user_id_for_path(normalized_id)
    user_dir = os.path.join(USER_SESSIONS_ROOT, safe_user_dir)
    os.makedirs(user_dir, exist_ok=True)
    return user_dir

def session_file_path(user_id_str: str, session_id: str) -> str:
    """Sá»¬A Äá»”I: Láº¥y Ä‘Æ°á»ng dáº«n file session Cá»¦A USER."""
    normalized_id = _normalize_user_id(user_id_str)
    user_dir = get_user_sessions_dir(normalized_id)
    return os.path.join(user_dir, f"{session_id}.json")

def save_chat_history(user_id_str: str, session_id: str, chat_history: list):
    """Sá»¬A Äá»”I: ThÃªm user_id_str."""
    try:
        path = session_file_path(user_id_str, session_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(chat_history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"âš ï¸ Lá»—i khi lÆ°u há»™i thoáº¡i {user_id_str}/{session_id}: {e}")

def load_chat_history(user_id_str: str, session_id: str) -> list:
    """Sá»¬A Äá»”I: ThÃªm user_id_str."""
    path = session_file_path(user_id_str, session_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"âš ï¸ Lá»—i khi Ä‘á»c há»™i thoáº¡i {user_id_str}/{session_id}: {e}")
    return []

def delete_session(user_id_str: str, session_id: str) -> bool:
    """Sá»¬A Äá»”I: ThÃªm user_id_str."""
    path = session_file_path(user_id_str, session_id)
    if os.path.exists(path):
        os.remove(path)
        return True
    return False
# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 621)
def list_sessions(user_id_str: str) -> List[dict]:
    """
    Sá»¬A Äá»”I: Láº¥y danh sÃ¡ch session Cá»¦A USER.
    Äá»c file JSON Ä‘á»ƒ láº¥y tin nháº¯n Ä‘áº§u tiÃªn lÃ m label.
    Tráº£ vá» List[dict] vá»›i 'session_id' vÃ  'label'.
    """
    user_dir = get_user_sessions_dir(user_id_str)
    sessions_data = []
    
    for f in os.listdir(user_dir):
        if not f.endswith(".json"):
            continue
            
        file_path = os.path.join(user_dir, f)
        session_id = f[:-5] # "session_2025..."
        label = session_id # TÃªn dá»± phÃ²ng
        mod_time = 0
        
        try:
            mod_time = os.path.getmtime(file_path)
            
            # --- Má»šI: Äá»c file JSON Ä‘á»ƒ láº¥y label ---
            with open(file_path, "r", encoding="utf-8") as json_file:
                chat_history = json.load(json_file)
                
                # TÃ¬m tin nháº¯n 'user' Ä‘áº§u tiÃªn
                first_user_message = "" # Báº¯t Ä‘áº§u rá»—ng
                if isinstance(chat_history, list):
                    for msg in chat_history:
                        role = (msg.get("role") or "").lower()
                        content = (msg.get("content") or "").strip()
                        if role == "user" and content:
                            first_user_message = content
                            break
                
                if not first_user_message:
                    first_user_message = "(Há»™i thoáº¡i trá»‘ng)"
                
                # Cáº¯t ngáº¯n náº¿u quÃ¡ dÃ i
                if len(first_user_message) > 50:
                    label = first_user_message[:50] + "..."
                else:
                    label = first_user_message
            # --- Káº¾T THÃšC Äá»ŒC FILE ---
            
            sessions_data.append({
                "session_id": session_id,
                "label": label,
                "mod_time": mod_time
            })
            
        except Exception as e:
            # Náº¿u lá»—i (vÃ­ dá»¥ file rá»—ng), váº«n thÃªm vÃ o
            print(f"Lá»—i khi Ä‘á»c session {file_path}: {e}")
            sessions_data.append({
                "session_id": session_id,
                "label": label, # DÃ¹ng tÃªn dá»± phÃ²ng
                "mod_time": mod_time
            })
    
    # Sáº¯p xáº¿p theo thá»i gian (má»›i nháº¥t trÆ°á»›c)
    sorted_sessions = sorted(sessions_data, key=lambda x: x["mod_time"], reverse=True)
    return sorted_sessions

# =========================================================
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1210)
def _save_image_and_note(
    vectorstore: Any,
    src_path: str, 
    user_text: str, 
    original_name: str,
    fact_key: str = "general",
    fact_label: str = "General" 
) -> Tuple[str, str]:
    """
    (Sá»¬A Lá»–I V94 - THÃŠM TIMESTAMP)
    """
    name = original_name or os.path.basename(src_path) or f"image-{uuid.uuid4().hex[:6]}"
    ext = os.path.splitext(name)[1]
    safe_name = f"{_timestamp()}-{uuid.uuid4().hex[:6]}{ext or '.jpg'}"
    
    dst = os.path.join(PUBLIC_FILES_DIR, safe_name) 
    shutil.copyfile(src_path, dst)
    
    original_content_str = f"[IMAGE] path={dst} | name={name} | note={user_text.strip() or '(no note)'}"
    vector_text_str = f"{fact_label} | {name} | {user_text.strip() or '(no note)'}"
    
    user_email = cl.user_session.get("user_email", "unknown")
    
    metadata = {
        "user_id": user_email,
        "fact_key": fact_key, 
        "fact_label": fact_label, 
        "file_type": "image",
        "original_content": original_content_str, 
        "entry_type": "file_master",
        "timestamp": datetime.now(VN_TZ).isoformat() # <-- ðŸš€ Sá»¬A Lá»–I V94
    }
    
    vectorstore.add_texts(texts=[vector_text_str], metadatas=[metadata])
    
    return dst, name

# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1700)
def _save_file_and_note(
    vectorstore: Any,
    src_path: str, 
    original_name: Optional[str], 
    user_text: str,
    fact_key: str = "general",
    fact_label: str = "General", 
    file_type: str = "file" 
) -> Tuple[str, str]:
    """
    WRAPPER: Gá»i file_manager.upload_file
    Giá»¯ láº¡i Ä‘á»ƒ backward compatibility vá»›i code cÅ©
    """
    user_email = cl.user_session.get("user_email", "unknown")
    name = original_name or os.path.basename(src_path) or f"file-{uuid.uuid4().hex[:6]}"
    
    # Gá»i module file_manager
    result = file_manager.upload_file(
        vectorstore=vectorstore,
        embeddings=None,  # KhÃ´ng cáº§n embeddings cho file master
        src_path=src_path,
        original_name=name,
        user_note=user_text,
        user_id=user_email,
        fact_key=fact_key,
        fact_label=fact_label,
        mime_type="",
        process_content=False  # Chá»‰ save metadata, khÃ´ng chunk
    )
    
    if result["success"]:
        return result["file_path"], result.get("file_name", name)
    else:
        raise Exception(result["message"])
def _get_text_splitter() -> RecursiveCharacterTextSplitter:
    """Táº¡o má»™t text splitter tiÃªu chuáº©n."""
    return RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
        is_separator_regex=False,
    )

# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1270)
def _load_and_process_document(
    vectorstore: Any,
    src_path: str, 
    original_name: str, 
    mime_type: str, 
    user_note: str,
    fact_key: str = "general",
    fact_label: str = "General" 
) -> Tuple[int, str]:
    """
    (Sá»¬A Lá»–I V94 - THÃŠM TIMESTAMP)
    1. (V94) ThÃªm timestamp vÃ o CHUNKS.
    2. (V94) ThÃªm timestamp vÃ o FILE_UNSUPPORTED/ERROR.
    """
    
    simple_file_type = _get_simple_file_type(mime_type, src_path)
    metadata_note = f"TrÃ­ch tá»« tÃ i liá»‡u: {original_name} | Ghi chÃº cá»§a ngÆ°á»i dÃ¹ng: {user_note}"
    text_content = ""
    
    # (Sá»¬A Lá»–I V94) Láº¥y timestamp 1 láº§n vÃ  user_email
    current_timestamp_iso = datetime.now(VN_TZ).isoformat()
    user_email = cl.user_session.get("user_email", "unknown")

    try:
        # 1. Äá»c ná»™i dung (logic khÃ´ng Ä‘á»•i)
        if "excel" in mime_type or src_path.endswith((".xlsx", ".xls")):
            df_dict = pd.read_excel(src_path, sheet_name=None)
            all_text = []
            for sheet_name, df in df_dict.items():
                md_table = df.to_markdown(index=False) 
                all_text.append(f"--- Sheet: {sheet_name} ---\n{md_table}")
            text_content = "\n\n".join(all_text)
        elif "pdf" in mime_type:
            reader = pypdf.PdfReader(src_path)
            all_text = [page.extract_text() or "" for page in reader.pages]
            text_content = "\n".join(all_text)
        elif "wordprocessingml" in mime_type or src_path.endswith(".docx"):
            doc = docx.Document(src_path)
            all_text = [p.text for p in doc.paragraphs]
            text_content = "\n".join(all_text)
        elif "text" in mime_type or src_path.endswith((".txt", ".md", ".py", ".js")):
            with open(src_path, "r", encoding="utf-8") as f:
                text_content = f.read()
        else:
            # --- (FILE KHÃ”NG Há»– TRá»¢) ---
            original_content_str = f"[FILE_UNSUPPORTED] path={src_path} | name={original_name} | note={user_note}"
            vector_text_str = f"{fact_label} | {original_name} | {user_note} | File khÃ´ng há»— trá»£"
            metadata = {
                "user_id": user_email,
                "fact_key": fact_key, 
                "fact_label": fact_label, 
                "file_type": simple_file_type,
                "original_content": original_content_str,
                "entry_type": "file_master",
                "timestamp": current_timestamp_iso # <-- ðŸš€ Sá»¬A Lá»–I V94
            }
            vectorstore.add_texts(texts=[vector_text_str], metadatas=[metadata])
            
            # (HÃ m _save_file_and_note Ä‘Ã£ Ä‘Æ°á»£c sá»­a V94)
            _save_file_and_note(vectorstore, src_path, original_name, user_note, fact_key, fact_label, simple_file_type) 
            return 0, original_name
            
        if not text_content.strip():
            raise ValueError("File rá»—ng hoáº·c khÃ´ng thá»ƒ trÃ­ch xuáº¥t ná»™i dung.")

        # 2. Cáº¯t nhá» (Chunking) (khÃ´ng Ä‘á»•i)
        text_splitter = _get_text_splitter()
        chunks = text_splitter.split_text(text_content)
        chunks_with_metadata = [
            f"{metadata_note}\n\n[Ná»˜I DUNG CHUNK]:\n{chunk}"
            for chunk in chunks
        ]

        # --- (LÆ¯U CHUNKS) ---
        chunk_metadatas = [{
            "user_id": user_email,
            "file_type": simple_file_type, 
            "fact_label": fact_label, 
            "fact_key": fact_key,
            "entry_type": "file_chunk",
            "timestamp": current_timestamp_iso # <-- ðŸš€ Sá»¬A Lá»–I V94
        } for _ in chunks_with_metadata] 
        
        vectorstore.add_texts(
            texts=chunks_with_metadata, 
            metadatas=chunk_metadatas
        )
        # --- Káº¾T THÃšC LÆ¯U CHUNKS ---
        
        # 5. LÆ°u báº£n ghi [FILE] (HÃ m nÃ y Ä‘Ã£ Ä‘Æ°á»£c sá»­a V94)
        _save_file_and_note(vectorstore, src_path, original_name, user_note, fact_key, fact_label, simple_file_type)
        
        return len(chunks_with_metadata), original_name

    except Exception as e:
        print(f"[ERROR] _load_and_process_document failed: {e}")
        
        # --- (LÆ¯U Lá»–I) ---
        original_content_str = f"[ERROR_PROCESSING_FILE] name={original_name} | note={user_note} | error={e}"
        vector_text_str = f"{fact_label} | {original_name} | {user_note} | Lá»—i xá»­ lÃ½ file"
        metadata = {
            "user_id": user_email,
            "fact_key": fact_key, 
            "fact_label": fact_label, 
            "file_type": simple_file_type,
            "original_content": original_content_str,
            "entry_type": "file_master",
            "timestamp": current_timestamp_iso # <-- ðŸš€ Sá»¬A Lá»–I V94
        }
        vectorstore.add_texts(texts=[vector_text_str], metadatas=[metadata])
        # --- Káº¾T THÃšC LÆ¯U Lá»–I ---
        
        raise
# =========================================================
# ðŸ§© Tiá»‡n Ã­ch xem bá»™ nhá»› (ÄÃ£ sá»­a Ä‘á»•i)
# =========================================================
def dump_all_memory_texts(vectorstore: Any) -> str: # <-- Sá»¬A
    """Sá»¬A Äá»”I: Nháº­n vectorstore cá»§a user."""
    try:
        user_email = cl.user_session.get("user_email", "unknown")
        raw = _vectorstore_get(vectorstore,
            where={"user_id": user_email},
            include=["documents"]
        )
        docs = decode_utf8_safe(raw.get("documents", []) or [])
        if not docs:
            return "ðŸ“­ Bá»™ nhá»› Ä‘ang trá»‘ng. ChÆ°a lÆ°u gÃ¬ cáº£."
        return "\n".join([f"{i+1}. {d}" for i, d in enumerate(docs)])
    except Exception as e:
        return f"âš ï¸ KhÃ´ng Ä‘á»c Ä‘Æ°á»£c bá»™ nhá»›: {e}"

# ==================== PATCH 5: Tá»I Æ¯U HÃ“A HÃ€M LIST_ACTIVE_FILES ====================
# THAY THáº¾ hÃ m list_active_files (khoáº£ng dÃ²ng 2132)

def list_active_files(vectorstore: Any) -> list[dict]:
    """
    WRAPPER: Gá»i file_manager.list_user_files
    Giá»¯ láº¡i Ä‘á»ƒ backward compatibility vá»›i code cÅ©
    """
    try:
        user_email = cl.user_session.get("user_email", "unknown")
        
        # Gá»i module file_manager
        files = file_manager.list_user_files(
            vectorstore=vectorstore,
            user_id=user_email,
            file_type=None,  # Láº¥y táº¥t cáº£ cÃ¡c loáº¡i file (image, pdf, excel, word, file)
            limit=100
        )
        
        # Convert sang format cÅ© Ä‘á»ƒ tÆ°Æ¡ng thÃ­ch
        out = []
        for f in files:
            metadata = f.get("metadata", {})
            content = metadata.get("original_content", "")
            
            # Parse ná»™i dung
            path_match = re.search(r"path=([^|]+)", content)
            name_match = re.search(r"name=([^|]+)", content)
            note_match = re.search(r"note=([^|]+)", content)
            
            if not path_match:
                continue
            
            file_path = path_match.group(1).strip()
            file_name = name_match.group(1).strip() if name_match else "unknown"
            user_note = note_match.group(1).strip() if note_match else "(khÃ´ng cÃ³)"
            
            saved_name = os.path.basename(file_path)
            file_type_str = metadata.get("file_type", "file")
            
            type_tag = f"[{file_type_str.upper()}]"
            if file_type_str == "image":
                type_tag = "[IMAGE]"
            elif file_type_str == "text":
                continue  # Bá» qua file text
            
            ts_str = metadata.get("timestamp", "1970-01-01T00:00:00+00:00")
            fact_key = metadata.get("fact_key", "other")
            fact_label = metadata.get("fact_label", fact_key.replace("_", " ").title() if fact_key else "Other")
            
            out.append({
                "doc_id": f["id"],
                "file_path": file_path,
                "saved_name": saved_name,
                "original_name": file_name,
                "note": user_note,
                "type": type_tag,
                "timestamp_str": ts_str,
                "fact_key": fact_key,
                "fact_label": fact_label
            })
        
        # Sáº¯p xáº¿p theo timestamp (má»›i nháº¥t lÃªn Ä‘áº§u)
        return sorted(out, key=lambda x: x["timestamp_str"], reverse=True)
        
    except Exception as e:
        print(f"[âŒ ERROR] Lá»—i list_active_files: {e}")
        import traceback
        traceback.print_exc()
        return []



# =========================================================
# ðŸ§  TrÃ­ch FACT (Sá»¬ Dá»¤NG LLM) - (HÃ m má»›i)
# =========================================================
async def _extract_fact_from_llm(llm: ChatOpenAI, noi_dung: str) -> List[str]:
    """
    Sá»­ dá»¥ng LLM Ä‘á»ƒ tá»± Ä‘á»™ng phÃ¢n loáº¡i vÄƒn báº£n thÃ nh "Fact" (sá»± tháº­t).
    Thay tháº¿ cho hÃ m _extract_facts() thá»§ cÃ´ng.
    """
    
    # Prompt yÃªu cáº§u LLM phÃ¢n loáº¡i
    prompt_template = f"""Báº¡n lÃ  má»™t chuyÃªn gia trÃ­ch xuáº¥t "Fact" (sá»± tháº­t) tá»« vÄƒn báº£n.

VÄƒn báº£n cá»§a ngÆ°á»i dÃ¹ng: "{noi_dung}"

Nhiá»‡m vá»¥ cá»§a báº¡n:
1. PhÃ¢n tÃ­ch vÄƒn báº£n.
2. Náº¿u nÃ³ chá»©a má»™t thÃ´ng tin cá»‘t lÃµi (tÃªn, sÄ‘t, sá»Ÿ thÃ­ch, Ä‘á»‹a chá»‰, thÃ´ng tin cÃ¡ nhÃ¢n, váº­t nuÃ´i, v.v.), hÃ£y táº¡o má»™t "fact_key" (dáº¡ng snake_case, vÃ­ dá»¥: 'ho_ten', 'so_thich_an_uong', 'vat_nuoi').
3. Tráº£ vá» má»™t chuá»—i duy nháº¥t theo Ä‘á»‹nh dáº¡ng: "FACT: fact_key = [VÄƒn báº£n gá»‘c cá»§a ngÆ°á»i dÃ¹ng]"

VÃ Dá»¤:
- Input: "tÃ´i tÃªn lÃ  Nam" -> Output: "FACT: ho_ten = tÃ´i tÃªn lÃ  Nam"
- Input: "tÃ´i thÃ­ch Äƒn phá»Ÿ" -> Output: "FACT: so_thich_an_uong = tÃ´i thÃ­ch Äƒn phá»Ÿ"
- Input: "tÃ´i thÃ­ch nuÃ´i chÃ³" -> Output: "FACT: vat_nuoi = tÃ´i thÃ­ch nuÃ´i chÃ³"
- Input: "sÄ‘t cá»§a tÃ´i lÃ  0909" -> Output: "FACT: so_dien_thoai = sÄ‘t cá»§a tÃ´i lÃ  0909"
- Input: "hÃ´m nay trá»i Ä‘áº¹p" -> Output: "KHONG_CO_FACT"
- Input: "chÃ o báº¡n" -> Output: "KHONG_CO_FACT"

Báº¡n CHá»ˆ Ä‘Æ°á»£c tráº£ lá»i báº±ng chuá»—i fact (vÃ­ dá»¥: "FACT: ho_ten = tÃ´i tÃªn lÃ  Nam") hoáº·c chuá»—i "KHONG_CO_FACT".
KHÃ”NG Ä‘Æ°á»£c giáº£i thÃ­ch.
"""
    try:
        # Gá»i LLM
        resp = await llm.ainvoke(prompt_template)
        result_str = resp.content.strip()
        
        # 4. Xá»­ lÃ½ káº¿t quáº£
        if result_str.startswith("FACT:") and "=" in result_str:
            print(f"[Debug LLM Fact] LLM Ä‘Ã£ trÃ­ch xuáº¥t: {result_str}")
            return [result_str] # Tráº£ vá» má»™t danh sÃ¡ch (list) chá»©a 1 fact
        else:
            print(f"[Debug LLM Fact] LLM khÃ´ng tÃ¬m tháº¥y fact (hoáº·c tráº£ vá»: {result_str})")
            return [] # Tráº£ vá» danh sÃ¡ch rá»—ng

    except Exception as e:
        print(f"âŒ Lá»—i khi gá»i LLM trÃ­ch xuáº¥t fact: {e}")
        return [] # Tráº£ vá» danh sÃ¡ch rá»—ng náº¿u cÃ³ lá»—i

# =========================================================
# ðŸ”” Push API & Scheduler Helpers (Gá»˜P Tá»ª CODE CÅ¨)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 872)
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 900)
async def ui_show_all_memory():
    """(Sá»¬A Lá»–I V94 - Sáº®P Xáº¾P THEO TIMESTAMP)
    Hiá»ƒn thá»‹ táº¥t cáº£ ghi chÃº (trá»« file/image) 
    vá»›i nÃºt xÃ³a, Má»šI NHáº¤T LÃŠN Äáº¦U.
    """
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return
    
    # Pháº£i cháº¡y sync - Láº¥y táº¥t cáº£ text, sau Ä‘Ã³ lá»c chunk
    def _get_docs_sync():
        return _vectorstore_get(vectorstore, 
            where={"file_type": "text"},
            include=["documents", "metadatas", "ids"]  # PHáº¢I BAO Gá»’M "ids"!
        )
    
    raw_data = await asyncio.to_thread(_get_docs_sync)
    
    all_ids = decode_utf8_safe(raw_data.get("ids", []))
    all_docs = decode_utf8_safe(raw_data.get("documents", []))
    all_metadatas = raw_data.get("metadatas", [])
    
    # DEBUG: Gá»­i message Ä‘á»ƒ tháº¥y log
    debug_msg = f"ðŸ” DEBUG: Tá»•ng {len(all_docs)} docs text"
    await cl.Message(content=debug_msg).send()
    
    # In terminal
    print(f"\n{'='*60}")
    print(f"[DEBUG] ui_show_all_memory V1: Tá»•ng {len(all_docs)} docs")
    for i in range(min(10, len(all_docs))):
        meta = all_metadatas[i]
        entry_type = meta.get('entry_type', 'N/A')
        print(f"[DEBUG] Doc #{i}: entry_type='{entry_type}', preview={all_docs[i][:60]}...")
    
    # Lá»c bá» chunks (chá»‰ giá»¯ master: entry_type khÃ´ng pháº£i file_chunk)
    ids, docs, metadatas = [], [], []
    chunk_count = 0
    for i, (doc_id, doc, meta) in enumerate(zip(all_ids, all_docs, all_metadatas)):
        entry_type = meta.get("entry_type", "")
        # Bá» qua chunks (chá»‰ giá»¯ text gá»‘c vÃ  file_master)
        if entry_type != "file_chunk":
            ids.append(doc_id)
            docs.append(doc)
            metadatas.append(meta)
        else:
            chunk_count += 1
            if chunk_count <= 3:  # Chá»‰ log 3 chunk Ä‘áº§u
                print(f"[DEBUG] âŒ Filtered chunk #{chunk_count}: {doc[:60]}...")
    
    print(f"[DEBUG] âœ… Kept: {len(docs)} docs | âŒ Filtered: {chunk_count} chunks")
    print(f"{'='*60}\n")
    
    await cl.Message(content=f"ðŸ” Sau lá»c: {len(docs)} ghi chÃº | Bá» {chunk_count} chunks").send()
    
    if not docs:
        await cl.Message(content="ðŸ“­ Bá»™ nhá»› Ä‘ang trá»‘ng. ChÆ°a lÆ°u gÃ¬ cáº£.").send()
        return

    notes_found = 0
    await cl.Message(content="ðŸ“ **CÃ¡c ghi chÃº Ä‘Ã£ lÆ°u (VÄƒn báº£n - Má»›i nháº¥t lÃªn Ä‘áº§u):**").send()
    
    # --- ðŸš€ Sá»¬A Lá»–I V94 (Sáº®P Xáº¾P) ðŸš€ ---
    # (DÃ¹ng helper V94 Ä‘Ã£ táº¡o á»Ÿ BÆ°á»›c 1)
    sorted_results = _helper_sort_results_by_timestamp(ids, docs, metadatas)
    
    for doc_id, content, metadata in sorted_results:
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V94 ðŸš€ --- 
    
        if not content: continue 
        
        # (Bá»™ lá»c nÃ y giá»¯ nguyÃªn, máº·c dÃ¹ 'where' Ä‘Ã£ lá»c)
        if content.startswith(("[FILE]", "[IMAGE]", "[REMINDER_", 
           "[ERROR_PROCESSING_FILE]", "[FILE_UNSUPPORTED]", 
           "TrÃ­ch tá»« tÃ i liá»‡u:", "FACT:")):
            continue
        
        notes_found += 1
        
        # Hiá»ƒn thá»‹ ná»™i dung trÆ°á»›c
        if len(content) > 150 or "\n" in content:
            summary = "â€¢ " + (content.split('\n', 1)[0] or content).strip()[:150] + "..."
            display_content = summary
        else:
            display_content = f"â€¢ {content}"
        
        # Táº¡o message
        msg = cl.Message(content=display_content)
        
        # Táº¡o actions (KHÃ”NG dÃ¹ng msg.id vÃ¬ chÆ°a cÃ³ giÃ¡ trá»‹)
        actions = [
            cl.Action(
                name="delete_note", 
                payload={"doc_id": doc_id},  # Chá»‰ cáº§n doc_id
                label="ðŸ—‘ï¸ XÃ³a"
            )
        ]
        
        # ðŸ” ThÃªm nÃºt debug xem chunks (chá»‰ cho parent_doc)
        entry_type = metadata.get("entry_type", "")
        if entry_type == "parent_doc":
            actions.append(
                cl.Action(
                    name="show_chunks_debug",
                    payload={"doc_id": doc_id},
                    label="ðŸ” Xem chunks"
                )
            )
        
        # ThÃªm nÃºt xem chi tiáº¿t náº¿u ná»™i dung dÃ i
        if len(content) > 150 or "\n" in content:
            actions.append(
                cl.Action(
                    name="show_note_detail", 
                    payload={"doc_id": doc_id},
                    label="ðŸ“„ Xem chi tiáº¿t"
                )
            )
        
        msg.actions = actions
        await msg.send()

    if notes_found == 0:
         await cl.Message(content="ðŸ“­ KhÃ´ng tÃ¬m tháº¥y ghi chÃº vÄƒn báº£n nÃ o (chá»‰ cÃ³ file/lá»‹ch nháº¯c).").send()

# --- Helper: Retry cho Push API ---
from requests.adapters import HTTPAdapter
try:
    from urllib3.util.retry import Retry
except Exception:
    from importlib import import_module
    Retry = import_module("requests.packages.urllib3.util.retry").Retry

def make_retry():
    try:
        return Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=(500, 502, 503, 504),
            allowed_methods=frozenset(["POST"]),
        )
    except TypeError:
        return Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=(500, 502, 503, 504),
            method_whitelist=frozenset(["POST"]),
        )

PUSH_SESSION = requests.Session()
_retry = make_retry()
PUSH_SESSION.mount("http://",  HTTPAdapter(max_retries=_retry))
PUSH_SESSION.mount("https://", HTTPAdapter(max_retries=_retry))

def _call_push_api_frappe(payload: dict) -> tuple[bool, int, str]:
    """Gá»i Frappe createpushnoti. Tráº£ vá» (ok, status_code, text)."""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"token {PUSH_API_TOKEN}",
    }
    try:
        resp = PUSH_SESSION.post(
            PUSH_API_URL,
            json=payload,
            headers=headers,
            timeout=(3.05, PUSH_TIMEOUT),
            verify=PUSH_VERIFY_TLS,
        )
        return (200 <= resp.status_code < 300), resp.status_code, (resp.text or "")
    except Exception as e:
        return False, -1, f"exception: {e}"

# (THÃŠM HÃ€M Má»šI NÃ€Y - khoáº£ng dÃ²ng 920)

def _call_change_password_api(emailid: str, newpass: str) -> tuple[bool, int, str]:
    """(Má»šI) Gá»i API bÃªn ngoÃ i Ä‘á»ƒ Ä‘á»“ng bá»™ Ä‘á»•i máº­t kháº©u."""
    
    # Kiá»ƒm tra xem URL Ä‘Ã£ Ä‘Æ°á»£c cáº¥u hÃ¬nh chÆ°a
    if not CHANGEPASS_API_URL:
        print("âš ï¸ [ChangePass] Bá» qua: Biáº¿n CHANGEPASS_API_URL chÆ°a Ä‘Æ°á»£c cÃ i Ä‘áº·t trong .env.")
        return False, 0, "url_not_configured"
        
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"token {PUSH_API_TOKEN}", # DÃ¹ng chung token cá»§a Push
    }
    
    # Payload theo yÃªu cáº§u cá»§a báº¡n (emailid, newpass)
    payload = {
        "emailid": emailid,
        "newpass": newpass
    }
    
    print(f"ðŸ“ž [ChangePass] Äang gá»i API Ä‘á»“ng bá»™ pass cho: {emailid}...")
    
    try:
        resp = PUSH_SESSION.post( # DÃ¹ng chung PUSH_SESSION (Ä‘Ã£ cÃ³ retry)
            CHANGEPASS_API_URL,
            json=payload, # Gá»­i dáº¡ng JSON
            headers=headers,
            timeout=(3.05, PUSH_TIMEOUT),
            verify=PUSH_VERIFY_TLS,
        )
        return (200 <= resp.status_code < 300), resp.status_code, (resp.text or "")
    except Exception as e:
        return False, -1, f"exception: {e}"
    
# (DÃ¡n khá»‘i code nÃ y vÃ o khoáº£ng dÃ²ng 3700)

def _get_current_month_dates():
    """Helper: Láº¥y ngÃ y Ä‘áº§u vÃ  ngÃ y cuá»‘i cá»§a thÃ¡ng hiá»‡n táº¡i."""
    today = datetime.now(VN_TZ).date()
    # NgÃ y Ä‘áº§u thÃ¡ng
    first_day = today.replace(day=1)
    # NgÃ y cuá»‘i thÃ¡ng
    _, last_day_num = calendar.monthrange(today.year, today.month)
    last_day = today.replace(day=last_day_num)
    
    return first_day.strftime("%Y-%m-%d"), last_day.strftime("%Y-%m-%d")

class ChartDashboardSchema(BaseModel):
    query: str = Field(..., description="CÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng vá» dashboard, vÃ­ dá»¥: 'phÃ¢n tÃ­ch dashboard', 'tÃ³m táº¯t doanh sá»‘ thÃ¡ng nÃ y'")

@tool("goi_chart_dashboard", args_schema=ChartDashboardSchema)
async def goi_chart_dashboard(query: str) -> str:
    """
    (Sá»¬A Lá»–I) Láº¥y dá»¯ liá»‡u tá»« API Chart Dashboard (dÃ¹ng URL hardcoded),
    phÃ¢n tÃ­ch báº±ng LLM vÃ  tráº£ vá» tÃ³m táº¯t.
    """
    llm = cl.user_session.get("llm_logic")
    if not llm: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic."

    try:
        # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (DÃ™NG API HARDCODED) ðŸš€ ---
        # 1. Kiá»ƒm tra xem URL Ä‘Ã£ Ä‘Æ°á»£c khai bÃ¡o chÆ°a
        if not CHART_API_URL:
            return "âŒ Lá»—i: Biáº¿n CHART_API_URL chÆ°a Ä‘Æ°á»£c khai bÃ¡o (khoáº£ng dÃ²ng 111)."
            
        url = CHART_API_URL # <-- Sá»¬A: DÃ¹ng URL Ä‘Ã£ khai bÃ¡o
        # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---

        # 2. Láº¥y ngÃ y
        from_date, to_date = _get_current_month_dates()
        
        # 3. Chuáº©n bá»‹ gá»i API
        headers = {"Authorization": f"token {PUSH_API_TOKEN}"}
        params = {"from_date": from_date, "to_date": to_date}

        print(f"ðŸ“ž [ChartDashboard] Äang gá»i API: {url} vá»›i params: {params}")

        # 4. Gá»i API (Pháº£i cháº¡y sync trong thread)
        def _call_api_sync():
            resp = PUSH_SESSION.get(
                url,
                headers=headers,
                params=params, 
                timeout=(3.05, PUSH_TIMEOUT),
                verify=PUSH_VERIFY_TLS,
            )
            if 200 <= resp.status_code < 300:
                return resp.json()
            else:
                return {"error": f"API Error {resp.status_code}", "details": resp.text[:300]}
        
        api_data = await asyncio.to_thread(_call_api_sync)
        
        # 5. Chuyá»ƒn data thÃ nh JSON string
        data_str = json.dumps(api_data, indent=2, ensure_ascii=False)

        # 6. Táº¡o Prompt phÃ¢n tÃ­ch
        prompt = f"""Báº¡n lÃ  má»™t trá»£ lÃ½ phÃ¢n tÃ­ch dá»¯ liá»‡u kinh doanh cao cáº¥p.
        DÆ°á»›i Ä‘Ã¢y lÃ  dá»¯ liá»‡u bÃ¡o cÃ¡o thÃ´ (dáº¡ng JSON) tá»« API (tá»« {from_date} Ä‘áº¿n {to_date}):
        
        {data_str}

        CÃ¢u há»i/YÃªu cáº§u cá»§a ngÆ°á»i dÃ¹ng: "{query}"

        Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  phÃ¢n tÃ­ch dá»¯ liá»‡u JSON trÃªn vÃ  tráº£ vá» má»™t báº£n tÃ³m táº¯t/phÃ¢n tÃ­ch ngáº¯n gá»n.
        (Náº¿u dá»¯ liá»‡u tráº£ vá» cÃ³ 'error', hÃ£y bÃ¡o lá»—i Ä‘Ã³ cho ngÆ°á»i dÃ¹ng).
        """

        # 7. Gá»i LLM Ä‘á»ƒ phÃ¢n tÃ­ch
        resp_llm = await llm.ainvoke(prompt)
        analysis = resp_llm.content.strip()
        
        return f"ðŸ“Š **PhÃ¢n tÃ­ch Dashboard (tá»« {from_date} Ä‘áº¿n {to_date}):**\n\n{analysis}"

    except Exception as e:
        return f"âŒ Lá»—i khi phÃ¢n tÃ­ch dashboard: {e}"
# --- Helper: Quáº£n lÃ½ Scheduler ---
def ensure_scheduler():
    """Khá»Ÿi Ä‘á»™ng scheduler (1 láº§n) Vá»šI LÆ¯U TRá»® Bá»€N Bá»ˆ."""
    global SCHEDULER
    if SCHEDULER is None:
        try:
            SCHEDULER = AsyncIOScheduler(
                jobstores=jobstores,
                timezone=str(VN_TZ),
                job_defaults={"max_instances": 3, "coalesce": False}
            )
            SCHEDULER.start()
            print("[Scheduler] ÄÃ£ khá»Ÿi Ä‘á»™ng vá»›i PostgreSQL JobStore")
            # LÃªn lá»‹ch Ä‘á»“ng bá»™ User (dÃ¹ng MemoryJobStore - khÃ´ng persist)
            SCHEDULER.add_job(
                _sync_users_from_api_sync, # HÃ m worker (sync)
                trigger='interval',        # Kiá»ƒu láº·p
                minutes=1,                 # Thá»i gian láº·p
                id='sync_users_job',       # TÃªn job (Ä‘á»ƒ khÃ´ng bá»‹ trÃ¹ng)
                jobstore='memory',         # âœ… DÃ¹ng memory store - khÃ´ng lÆ°u vÃ o DB
                replace_existing=True,
                next_run_time=datetime.now(VN_TZ) + timedelta(seconds=5) # Cháº¡y láº§n Ä‘áº§u sau 5s
            )
            print("âœ… [Scheduler] ÄÃ£ lÃªn lá»‹ch Ä‘á»“ng bá»™ User (má»—i 3 phÃºt - memory store).")
        except Exception as e:
            print(f"[Scheduler] Lá»–I NGHIÃŠM TRá»ŒNG KHI KHá»žI Äá»˜NG: {e}")
            print("[Scheduler] Lá»–I: CÃ³ thá»ƒ báº¡n cáº§n xÃ³a file 'memory_db/jobs.sqlite' náº¿u cáº¥u trÃºc DB thay Ä‘á»•i.")
            SCHEDULER = None
            
def _fmt_dt(dt):
    try:
        return dt.astimezone(VN_TZ).strftime("%Y-%m-%d %H:%M:%S %z")
    except Exception:
        return str(dt)

def _job_kind(job_id: str, trigger) -> str:
    """Wrapper for reminder_manager.get_job_kind"""
    return rm.get_job_kind(job_id, trigger)

def list_active_reminders() -> list[dict]:
    """Wrapper for reminder_manager.list_active_reminders"""
    if not SCHEDULER:
        ensure_scheduler()
    return rm.list_active_reminders(SCHEDULER, ACTIVE_ESCALATIONS, _job_kind, _fmt_dt)

def remove_reminder(job_id: str, session_id: Union[str, None] = None) -> Tuple[bool, str]:
    """Há»§y 1 job theo id. Náº¿u cÃ³ session_id: táº¯t luÃ´n leo thang."""
    return rm.remove_reminder(SCHEDULER, job_id, session_id, _cancel_escalation)

def _sanitize_filename(text: str) -> str:
    """Biáº¿n má»™t chuá»—i báº¥t ká»³ thÃ nh tÃªn file an toÃ n."""
    return rm.sanitize_filename(text)

# --- Helper: Parse thá»i gian ---
# VN_DOW moved to reminder_manager.py
VN_DOW = rm.VN_DOW

def _parse_hm(txt: str) -> tuple[int, int]:
    """RÃºt hour:minute tá»« chuá»—i (8h, 08:30, 8h30, 20h05...). Máº·c Ä‘á»‹nh 08:00."""
    return rm.parse_hour_minute(txt)
    m = re.search(r"\b(\d{1,2})h\b", txt)
    if m:
        hh = int(m.group(1)); return max(0, min(23, hh)), 0
    m = re.search(r"\b(\d{1,2})\b", txt)  # chá»‰ giá»
    if m:
        hh = int(m.group(1)); return max(0, min(23, hh)), 0
    return 8, 0  # default 08:00

def detect_cron_schedule(thoi_gian: str):
    """
    Tráº£ vá» dict {'type': 'weekly'/'monthly'/'daily', 'trigger': CronTrigger(...)}
    náº¿u phÃ¡t hiá»‡n cÃ¢u dáº¡ng: 'thá»© 4 hÃ ng tuáº§n 8:30', 'ngÃ y 1 hÃ ng thÃ¡ng 09:00', 'má»—i ngÃ y 7h'.
    """
    low = (thoi_gian or "").lower().strip()

    if ("hÃ ng tuáº§n" in low) or ("hang tuan" in low):
        dow = None
        for k, v in VN_DOW.items():
            if k in low:
                dow = v; break
        if dow:
            hh, mm = _parse_hm(low)
            trig = CronTrigger(day_of_week=dow, hour=hh, minute=mm, timezone=VN_TZ)
            return {"type": "weekly", "trigger": trig}

    if ("hÃ ng thÃ¡ng" in low) or ("hang thang" in low):
        m = re.search(r"ngÃ y\s*(\d{1,2})|ngay\s*(\d{1,2})", low)
        if m:
            day = int(m.group(1) or m.group(2))
            day = max(1, min(31, day))
            hh, mm = _parse_hm(low)
            trig = CronTrigger(day=day, hour=hh, minute=mm, timezone=VN_TZ)
            return {"type": "monthly", "trigger": trig}

    if ("má»—i ngÃ y" in low) or ("moi ngay" in low) or ("hÃ ng ngÃ y" in low) or ("hang ngay" in low):
        hh, mm = _parse_hm(low)
        trig = CronTrigger(hour=hh, minute=mm, timezone=VN_TZ)
        return {"type": "daily", "trigger": trig}

    return None

def parse_repeat_to_seconds(text: str) -> int:
    if not text:
        return 0
    t = (text or "").lower().strip()
    m = re.search(r"(má»—i|moi|láº·p láº¡i|lap lai)\s+(\d+)\s*(giÃ¢y|giay|phÃºt|phut|giá»|gio|s|m|h)\b", t)
    m2 = re.search(r"(every)\s+(\d+)\s*(s|m|h)\b", t)
    unit = None; val = None
    if m:
        val = int(m.group(2)); unit = m.group(3)
    elif m2:
        val = int(m2.group(2)); unit = m2.group(3)
    else:
        return 0

    if unit in ("giÃ¢y","giay","s"):
        return val
    if unit in ("phÃºt","phut","m"):
        return val * 60
    if unit in ("giá»","gio","h"):
        return val * 3600
    return 0
# (ThÃªm hÃ m má»›i nÃ y vÃ o khoáº£ng dÃ²ng 1150)
# (ThÃªm hÃ m má»›i nÃ y vÃ o khoáº£ng dÃ²ng 1150)
# (DÃN 2 HÃ€M HELPER Má»šI NÃ€Y VÃ€O - KHOáº¢NG DÃ’NG 1140)

def _get_start_of_day(dt: datetime) -> datetime:
    """Helper: Láº¥y 00:00:00 cá»§a má»™t ngÃ y (trong VN_TZ)."""
    return VN_TZ.localize(datetime(dt.year, dt.month, dt.day, 0, 0, 0))

def _get_end_of_day(dt: datetime) -> datetime:
    """Helper: Láº¥y 23:59:59 cá»§a má»™t ngÃ y (trong VN_TZ)."""
    return VN_TZ.localize(datetime(dt.year, dt.month, dt.day, 23, 59, 59))
async def _llm_parse_dt(llm: ChatOpenAI, when_str: str) -> datetime:
    """
    (Má»šI) DÃ¹ng LLM (GPT) Ä‘á»ƒ phÃ¢n tÃ­ch thá»i gian tá»± nhiÃªn cá»§a ngÆ°á»i dÃ¹ng.
    """
    now_vn = datetime.now(VN_TZ)
    prompt = f"""
    BÃ¢y giá» lÃ : {now_vn.isoformat()} ( mÃºi giá» Asia/Ho_Chi_Minh)
    
    Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  phÃ¢n tÃ­ch chuá»—i thá»i gian tá»± nhiÃªn cá»§a ngÆ°á»i dÃ¹ng vÃ  chuyá»ƒn nÃ³ thÃ nh má»™t chuá»—i ISO 8601 Äáº¦Y Äá»¦.
    Chá»‰ tráº£ vá» chuá»—i ISO (vÃ­ dá»¥: '2025-11-07T10:00:00+07:00') vÃ  KHÃ”NG CÃ“ Báº¤T Ká»² GIáº¢I THÃCH NÃ€O.
    
    Input: "{when_str}"
    Output:
    """
    try:
        resp = await llm.ainvoke(prompt)
        iso_str = resp.content.strip().strip("`'\"")
        
        # DÃ¹ng dtparser Ä‘á»ƒ parse chuá»—i ISO 8601 mÃ  LLM tráº£ vá»
        dt = dtparser.isoparse(iso_str)
        print(f"[LLM Parse] GPT Ä‘Ã£ phÃ¢n tÃ­ch '{when_str}' -> '{iso_str}'")
        return dt.astimezone(VN_TZ) # Äáº£m báº£o Ä‘Ãºng timezone
        
    except Exception as e:
        print(f"âŒ Lá»—i _llm_parse_dt: {e}. Tráº£ vá» 'now + 1 min'")
        return now_vn + timedelta(minutes=1)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 1163)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 1163)

async def parse_when_to_dt(when_str: str) -> datetime: # <-- THÃŠM ASYNC
    """
    (ÄÃƒ Sá»¬A Lá»–I)
    Chuyá»ƒn tiáº¿ng Viá»‡t tá»± nhiÃªn -> datetime (Asia/Ho_Chi_Minh).
    Æ¯u tiÃªn cÃ¡c logic Ä‘Æ¡n giáº£n (trong 1 phÃºt, 1 giá»),
    náº¿u tháº¥t báº¡i, dÃ¹ng LLM Ä‘á»ƒ phÃ¢n tÃ­ch thá»i gian phá»©c táº¡p.
    """
    text_raw = (when_str or "").strip().lower()
    if not text_raw:
        raise ValueError("Thiáº¿u thá»i gian nháº¯c")
    now = datetime.now(VN_TZ)
    text_raw = re.sub(r"\s+", " ", text_raw).strip()

    # 1. Logic Ä‘Æ¡n giáº£n (giá»¯ nguyÃªn)
    m = re.search(r"(trong\s+)?(\d+)\s*(phÃºt|min|phut)\s*(ná»¯a|nua)?", text_raw)
    if m:
        plus_min = int(m.group(2))
        return now + timedelta(minutes=plus_min)

    # (Sá»¬A Lá»–I) Chá»‰ khá»›p 'giá»' náº¿u KHÃ”NG Ä‘i kÃ¨m 'sÃ¡ng/chiá»u/tá»‘i/mai'
    if "sÃ¡ng" not in text_raw and "chieu" not in text_raw and "tá»‘i" not in text_raw and "mai" not in text_raw and "nay" not in text_raw:
        m = re.search(r"(trong\s+)?(\d+)\s*(giá»|gio|g|tiáº¿ng|tieng|h)\s*(ná»¯a|nua)?", text_raw)
        if m:
            plus_hour = int(m.group(2))
            return now + timedelta(hours=plus_hour)

    # 2. Logic phá»©c táº¡p -> DÃ¹ng LLM (GPT)
    llm = cl.user_session.get("llm_logic")
    if not llm:
        print("âš ï¸ Lá»—i parse_when_to_dt: KhÃ´ng tÃ¬m tháº¥y llm_logic. DÃ¹ng fallback.")
        return now + timedelta(minutes=1)
    
    # Gá»i helper LLM má»›i (pháº£i await)
    dt_guess = await _llm_parse_dt(llm, text_raw)
    return dt_guess
# (DÃN HÃ€M Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 1200)

def _get_simple_file_type(mime_type: str, path: str = "") -> str:
    """(Má»šI) Helper: Chuyá»ƒn mime_type/path thÃ nh 1 key Ä‘Æ¡n giáº£n."""
    mime = (mime_type or "").lower()
    ext = (path or "").lower()
    
    if "image" in mime or ext.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        return "image"
    if "pdf" in mime or ext.endswith(".pdf"):
        return "pdf"
    if "excel" in mime or "spreadsheet" in mime or ext.endswith((".xlsx", ".xls")):
        return "excel"
    if "word" in mime or "document" in mime or ext.endswith((".docx", ".doc")):
        return "word"
    if "text" in mime or ext.endswith((".txt", ".md", ".py", ".js", ".json")):
        return "text"
    return "file" # Chung chung
# --- Helper: Logic lÃµi cá»§a Scheduler (Sync) ---

def _cancel_escalation(user_id_str: str): # <-- Sá»¬A: Nháº­n user_id_str
    """
    (Sá»¬A Láº I) Chá»‰ dá»n dáº¹p bá»™ nhá»›. 
    Lá»‡nh 'remove_job' sáº½ Ä‘Æ°á»£c _tick_job_sync xá»­ lÃ½.
    """
    st = ACTIVE_ESCALATIONS.pop(user_id_str, None) # <-- Sá»¬A: DÃ¹ng user_id_str
    if st:
        print(f"[Escalation] ÄÃ£ dá»n dáº¹p in-memory cho {user_id_str}")
        
def _tick_job_sync_impl(user_id_str, text, repeat_job_id): # <-- Sá»¬A: Nháº­n user_id_str
    """
    (IMPLEMENTATION) HÃ m sync Ä‘á»ƒ APScheduler gá»i (cho escalation).
    ÄÆ°á»£c gá»i qua scheduler_jobs._tick_job_sync() wrapper
    """
    try:
        st = ACTIVE_ESCALATIONS.get(user_id_str) # <-- Sá»¬A: DÃ¹ng user_id_str
        if not st or st.get("acked"):
            try:
                if SCHEDULER:
                    SCHEDULER.remove_job(repeat_job_id)
                print(f"[Escalation] Tick: Job {repeat_job_id} Ä‘Ã£ ack/má»“ cÃ´i. ÄANG XÃ“A.")
            except Exception as e:
                print(f"[Escalation] Info: Job {repeat_job_id} Ä‘Ã£ bá»‹ xÃ³a (lá»—i: {e}).")
            ACTIVE_ESCALATIONS.pop(user_id_str, None) # <-- Sá»¬A: DÃ¹ng user_id_str
            return
            
        print(f"[Escalation] Tick: Gá»­i nháº¯c (sync) cho {user_id_str}")
        _do_push(user_id_str, text) # <-- Sá»¬A: DÃ¹ng user_id_str
        
    except Exception as e:
        print(f"[ERROR] _tick_job_sync crashed: {e}")

def _first_fire_escalation_job_impl(user_id_str, text, every_sec):
    """
    (IMPLEMENTATION) HÃ m (sync) Ä‘Æ°á»£c gá»i cho Láº¦N Äáº¦U TIÃŠN cá»§a 1 lá»‹ch leo thang.
    ÄÆ°á»£c gá»i qua scheduler_jobs._first_fire_escalation_job() wrapper
    """
    try:
        print(f"[Escalation] First fire (sync) for {user_id_str} at {datetime.now(VN_TZ)}")
        _do_push_impl(user_id_str, text)  # Gá»i _impl
        _schedule_escalation_after_first_fire(user_id_str, text, every_sec)
    except Exception as e:
        print(f"[ERROR] _first_fire_escalation_job crashed: {e}")

def _schedule_escalation_after_first_fire(user_id_str: str, noti_text: str, every_sec: int): # <-- Sá»¬A
    """(Sá»¬A Lá»–I) LÃªn lá»‹ch láº·p láº¡i (escalation) báº±ng hÃ m sync-safe."""
    repeat_job_id = f"repeat-{user_id_str}-{uuid.uuid4().hex[:6]}" # <-- Sá»¬A
    ACTIVE_ESCALATIONS[user_id_str] = {"repeat_job_id": repeat_job_id, "acked": False} # <-- Sá»¬A
    trigger = IntervalTrigger(seconds=every_sec, timezone=VN_TZ)
    if SCHEDULER:
        SCHEDULER.add_job(
           _tick_job_sync,
            trigger=trigger,
            id=repeat_job_id,
            args=[user_id_str, noti_text, repeat_job_id], # <--- Sá»¬A
            replace_existing=False,
            misfire_grace_time=10,
        )
        print(f"[Escalation] ÄÃ£ báº­t láº·p má»—i {every_sec}s vá»›i job_id={repeat_job_id} cho User {user_id_str}") # <-- Sá»¬A

def _do_push_impl(user_id_str: str, noti_text: str):
    """
    (IMPLEMENTATION) HÃ m (sync) thá»±c thi push - SIMPLIFIED VERSION
    Gá»­i trá»±c tiáº¿p vÃ o ACTIVE_SESSION_QUEUES cá»§a user (khÃ´ng qua GLOBAL_MESSAGE_QUEUE)
    """
    ts = datetime.now(VN_TZ).isoformat()
    
    # DEBUG: Log táº¥t cáº£ users Ä‘ang online
    user_key = (user_id_str or "").lower()
    print(f"[Push/Debug] ACTIVE_SESSION_QUEUES keys: {list(ACTIVE_SESSION_QUEUES.keys())}")
    print(f"[Push/Debug] Target user: {user_id_str}")
    
    # 1. Push message trá»±c tiáº¿p vÃ o session queues cá»§a user (náº¿u Ä‘ang online)
    try:
        content = f"â° ÄÃƒ Äáº¾N GIá»œ: {noti_text}\nðŸ•’ {ts}"
        msg_data = {
            "author": "Trá»£ lÃ½ â°",
            "content": content,
            "target_user_id": user_key
        }
        
        # Láº¥y táº¥t cáº£ session queues cá»§a user nÃ y
        queues_for_user = ACTIVE_SESSION_QUEUES.get(user_key, [])
        
        if queues_for_user:
            # User Ä‘ang online, gá»­i message vÃ o táº¥t cáº£ tabs
            sent_count = 0
            for session_queue in queues_for_user:
                if session_queue:
                    try:
                        # Gá»­i tá»« thread khÃ¡c vÃ o asyncio queue (thread-safe)
                        session_queue.put_nowait(msg_data)
                        sent_count += 1
                    except Exception as e:
                        print(f"[Push] âš ï¸ Lá»—i gá»­i vÃ o session queue: {e}")
            
            if sent_count > 0:
                print(f"[Push] âœ… ÄÃ£ gá»­i notification Ä‘áº¿n {sent_count} tab cá»§a user {user_id_str}")
            else:
                print(f"[Push] âš ï¸ User {user_id_str} cÃ³ {len(queues_for_user)} queues nhÆ°ng khÃ´ng gá»­i Ä‘Æ°á»£c")
        else:
            # User khÃ´ng online, lÆ°u táº¡m vÃ o PENDING_BROADCASTS
            PENDING_BROADCASTS.append(msg_data)
            print(f"[Push] ðŸ’¾ User {user_id_str} offline, lÆ°u vÃ o PENDING_BROADCASTS ({len(PENDING_BROADCASTS)} pending)")
            try:
                _store_pending_message_sync(user_key, msg_data)
            except Exception as e_pending:
                print(f"âŒ [Push] Lá»—i lÆ°u pending message: {e_pending}")
            
    except Exception as e:
        print(f"[Push] âŒ Lá»—i: {e}")

    # 1.5. Gá»­i Firebase Cloud Messaging (FCM) notification
    try:
        # Láº¥y FCM tokens cá»§a user tá»« database
        conn = _get_user_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT fcm_token FROM fcm_tokens WHERE user_email = ?", (user_id_str,))
        tokens = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        if tokens:
            # Táº¡o FCM message
            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title="â° Äáº¿n giá» nháº¯c viá»‡c",
                    body=noti_text[:100]
                ),
                data={
                    "type": "reminder",
                    "user": user_id_str,
                    "text": noti_text
                },
                tokens=tokens
            )
            
            # Gá»­i notification
            response = messaging.send_multicast(message)
            print(f"[Push] ðŸ”¥ FCM sent: {response.success_count}/{len(tokens)} success, {response.failure_count} failed")
            
            # XÃ³a tokens khÃ´ng há»£p lá»‡
            if response.failure_count > 0:
                for idx, result in enumerate(response.responses):
                    if not result.success:
                        invalid_token = tokens[idx]
                        conn = _get_user_db_conn()
                        cursor = conn.cursor()
                        cursor.execute("DELETE FROM fcm_tokens WHERE fcm_token = ?", (invalid_token,))
                        conn.commit()
                        conn.close()
                        print(f"[Push] ðŸ—‘ï¸ Removed invalid FCM token")
        else:
            print(f"[Push] â„¹ï¸ No FCM tokens for user {user_id_str}")
            
    except Exception as e:
        print(f"[Push] âš ï¸ FCM error: {e}")

    # 2. Gá»i API Frappe
    big_md = "# â° **NHáº®C VIá»†C**\n\n## " + noti_text + "\n\n**ðŸ•’ " + ts + "**"
    
    # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (THÃŠM 'user') ðŸš€ ---
    payload = { 
        "subject": "ðŸ”” Nháº¯c viá»‡c", 
        "notiname": big_md, 
        "url": PUSH_DEFAULT_URL,
        "for_user": user_id_str # <-- (Má»šI) THÃŠM TRÆ¯á»œNG 'user' MANG THEO EMAIL
    }
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
    
    ok, status, text = _call_push_api_frappe(payload)
    if ok:
        # (Cáº­p nháº­t log Ä‘á»ƒ dá»… theo dÃµi)
        print(f"[Push/API] OK status={status} (Ä‘Ã£ gá»­i 'user': {user_id_str})") 
    else:
        print(f"[Push/API] FAIL status={status} body={text[:300]}")

@cl.action_callback("delete_note")
async def _on_delete_note(action: cl.Action):
    """(Má»šI) Xá»­ lÃ½ xÃ³a má»™t ghi chÃº vÄƒn báº£n tá»« ChromaDB."""
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return

    # DEBUG: In ra toÃ n bá»™ payload
    print(f"[DEBUG delete_note] Full payload: {action.payload}")
    
    doc_id = action.payload.get("doc_id") if action.payload else None
    
    if not doc_id:
        await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c doc_id. Payload: {action.payload}").send()
        return

    try:
        # DÃ¹ng to_thread Ä‘á»ƒ xÃ³a (I/O)
        await asyncio.to_thread(_vectorstore_delete, vectorstore, ids=[doc_id])
        await cl.Message(content=f"âœ… ÄÃ£ xÃ³a ghi chÃº: {doc_id}").send()

    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i khi xÃ³a ghi chÃº: {e}").send()
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 985)
# (DÃN HÃ€M HELPER Má»šI NÃ€Y VÃ€O - KHOáº¢NG DÃ’NG 2270)

def _convert_to_watch_url(url: str) -> str:
    """Helper: Chuyá»ƒn Ä‘á»•i link embed/short cá»§a Youtube thÃ nh link 'watch'."""
    url = url.strip()
    
    # 1. Xá»­ lÃ½ link 'embed'
    if "youtube.com/embed/" in url:
        video_id = url.split("/embed/")[-1].split("?")[0]
        return f"https://www.youtube.com/watch?v={video_id}"
        
    # 2. Xá»­ lÃ½ link 'short' (youtu.be)
    if "youtu.be/" in url:
        video_id = url.split("youtu.be/")[-1].split("?")[0]
        return f"https://www.youtube.com/watch?v={video_id}"
        
    # 3. Tráº£ vá» link gá»‘c náº¿u khÃ´ng khá»›p
    return url
@cl.action_callback("edit_note")
async def _on_edit_note(action: cl.Action):
    """Xá»­ lÃ½ chá»‰nh sá»­a ghi chÃº - Gá»­i form nháº­p liá»‡u"""
    doc_id = action.payload.get("doc_id")
    current_content = action.payload.get("content", "")
    
    if not doc_id:
        await cl.Message(content="âŒ Thiáº¿u doc_id").send()
        return
    
    # Gá»­i message yÃªu cáº§u nháº­p ná»™i dung má»›i
    await cl.Message(
        content=f"âœï¸ **Chá»‰nh sá»­a ghi chÃº** (ID: `{doc_id}`)\n\n"
                f"ðŸ“ Ná»™i dung hiá»‡n táº¡i:\n```\n{current_content}\n```\n\n"
                f"ðŸ’¬ Vui lÃ²ng nháº­p ná»™i dung má»›i:"
    ).send()
    
    # LÆ°u doc_id vÃ o session Ä‘á»ƒ xá»­ lÃ½ sau
    cl.user_session.set("editing_note_id", doc_id)

@cl.action_callback("show_note_detail")
async def _on_show_note_detail(action: cl.Action):
    """(Má»šI) Xá»­ lÃ½ báº¥m nÃºt 'Xem chi tiáº¿t', Gá»¬I TIN NHáº®N Má»šI."""
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return

    doc_id = action.payload.get("doc_id")
    if not doc_id:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c doc_id.").send()
        return

    try:
        # Láº¥y ná»™i dung Ä‘áº§y Ä‘á»§ (dÃ¹ng thread)
        content = await asyncio.to_thread(_get_note_by_id_db, vectorstore, doc_id)
        
        if content:
            # --- Sá»¬A Lá»–I: KhÃ´ng dÃ¹ng Modal, Gá»­i tin nháº¯n má»›i ---
            await cl.Message(
                content=f"**Chi tiáº¿t Ghi chÃº (ID: {doc_id}):**\n```\n{content}\n```"
            ).send()
            # --- Káº¾T THÃšC Sá»¬A Lá»–I ---
        else:
            await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y ná»™i dung cho ID: {doc_id}").send()
            
    except Exception as e:
        # (Giá»¯ láº¡i traceback Ä‘á»ƒ debug náº¿u cÃ³ lá»—i khÃ¡c)
        print(f"âŒ Lá»—i nghiÃªm trá»ng trong _on_show_note_detail (ID: {doc_id}):")
        traceback.print_exc() 
        await cl.Message(content=f"âŒ Lá»—i khi má»Ÿ dschi tiáº¿t (Debug): {str(e)}").send()


@cl.action_callback("show_chunks_debug")
async def _on_show_chunks_debug(action: cl.Action):
    """ðŸ” DEBUG: Hiá»ƒn thá»‹ danh sÃ¡ch chunks cá»§a parent Ä‘á»ƒ test Sentence Window."""
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return

    doc_id = action.payload.get("doc_id")
    if not doc_id:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c doc_id.").send()
        return

    try:
        # 1. Láº¥y parent document Ä‘á»ƒ xem parent_id
        parent_data = await asyncio.to_thread(
            _vectorstore_get, vectorstore,
            ids=[doc_id],
            include=["metadatas"]
        )
        
        if not parent_data or not parent_data.get("metadatas"):
            await cl.Message(content=f"âŒ KhÃ´ng tÃ¬m tháº¥y document ID: {doc_id}").send()
            return
            
        parent_meta = decode_utf8_safe(parent_data["metadatas"][0])
        parent_id = parent_meta.get("parent_id")
        entry_type = parent_meta.get("entry_type", "N/A")
        
        # 2. Náº¿u lÃ  parent_doc, tÃ¬m cÃ¡c search_chunk con
        if entry_type == "parent_doc" and parent_id:
            # ChromaDB khÃ´ng há»— trá»£ nhiá»u Ä‘iá»u kiá»‡n where â†’ lá»c sau
            chunks_data = await asyncio.to_thread(
                _vectorstore_get, vectorstore,
                where={"parent_id": parent_id},
                include=["documents", "metadatas"]
            )
            
            all_chunks = chunks_data.get("documents", [])
            all_metas = chunks_data.get("metadatas", [])
            
            # Lá»c chá»‰ láº¥y search_chunk (bá» parent_doc)
            chunks_content = []
            chunks_meta = []
            for doc, meta in zip(all_chunks, all_metas):
                if meta.get("entry_type") == "search_chunk":
                    chunks_content.append(doc)
                    chunks_meta.append(meta)
            
            if not chunks_content:
                await cl.Message(content=f"ðŸ“ Parent ID: `{parent_id}`\n\nâš ï¸ KhÃ´ng tÃ¬m tháº¥y chunks con (cÃ³ thá»ƒ lÃ  ghi chÃº cÅ© trÆ°á»›c khi cÃ³ Sentence Window).").send()
                return
            
            # 3. Hiá»ƒn thá»‹ danh sÃ¡ch chunks
            msg = f"ðŸ” **DEBUG: Sentence Window Chunks**\n\n"
            msg += f"ðŸ“Œ **Parent ID:** `{parent_id}`\n"
            msg += f"ðŸ“„ **Entry Type:** `{entry_type}`\n"
            msg += f"ðŸ§© **Sá»‘ lÆ°á»£ng chunks:** {len(chunks_content)}\n\n"
            msg += "---\n\n"
            
            for i, (chunk, meta) in enumerate(zip(chunks_content, chunks_meta), 1):
                chunk_idx = meta.get("chunk_index", "?")
                msg += f"**Chunk {i} (index: {chunk_idx}):**\n"
                msg += f"```\n{chunk[:200]}{'...' if len(chunk) > 200 else ''}\n```\n\n"
            
            await cl.Message(content=msg).send()
        else:
            await cl.Message(content=f"â„¹ï¸ Document nÃ y khÃ´ng pháº£i parent_doc.\n\n**Entry Type:** `{entry_type}`\n**Parent ID:** `{parent_id or 'N/A'}`").send()
            
    except Exception as e:
        print(f"âŒ Lá»—i trong _on_show_chunks_debug:")
        traceback.print_exc()
        await cl.Message(content=f"âŒ Lá»—i: {str(e)}").send()
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 872)
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 1945)
async def display_interactive_list(where_clause: dict, title: str):
    """
    (Sá»¬A Lá»–I V94 - Sáº®P Xáº¾P THEO TIMESTAMP)
    HÃ m "TrÃ¡i Tim" (V61)
    1. (CÅ©) Láº¥y "documents" (cho text) VÃ€ "metadatas" (cho file/image).
    2. (Má»šI) Sáº¯p xáº¿p káº¿t quáº£ báº±ng helper V94.
    3. Hiá»ƒn thá»‹ (Má»šI NHáº¤T LÃŠN Äáº¦U).
    """
    
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return 0 
    
    user_email = cl.user_session.get("user_email", "unknown")
    
    # Gá»™p filter user_id vá»›i where_clause
    if where_clause:
        combined_where = {
            "$and": [
                {"user_id": user_email},
                where_clause
            ]
        }
    else:
        combined_where = {"user_id": user_email}

    try:
        await cl.Message(content=f"**{title} (Má»›i nháº¥t lÃªn Ä‘áº§u)**").send() # <-- (V94) ThÃªm
        
        results = await asyncio.to_thread(
            _vectorstore_get, vectorstore, 
            where=combined_where,
            include=["documents", "metadatas"] 
        )
        if results is None: results = {}

        ids = results.get("ids", [])
        docs = decode_utf8_safe(results.get("documents", []))
        metadatas = decode_utf8_safe(results.get("metadatas", []))

        if not ids:
            await cl.Message(content="ðŸ“­ KhÃ´ng tÃ¬m tháº¥y má»¥c nÃ o khá»›p vá»›i bá»™ lá»c nÃ y.").send()
            return 0

        found_count = 0
        
        # --- ðŸš€ Sá»¬A Lá»–I V94 (Sáº®P Xáº¾P) + V107 (NOTEGRID) ðŸš€ ---
        sorted_results = _helper_sort_results_by_timestamp(ids, docs, metadatas)
        
        # Thu tháº­p ghi chÃº text
        text_notes = []
        file_results = []
        
        for doc_id, document_text, metadata in sorted_results:
            if not metadata: metadata = {}
            file_type = metadata.get("file_type", "text")
            
            if file_type == "text":
                # Lá»c bá» cÃ¡c loáº¡i Ä‘áº·c biá»‡t
                content = document_text
                if content.startswith(("[REMINDER_", "FACT:", "[FILE_UNSUPPORTED]", "[ERROR_PROCESSING_FILE]")):
                    continue
                
                text_notes.append({
                    "doc_id": doc_id,
                    "content": content,
                    "timestamp": metadata.get("timestamp", "")
                })
            else:
                file_results.append((doc_id, document_text, metadata))
        
        # Hiá»ƒn thá»‹ ghi chÃº text
        if text_notes:
            if len(text_notes) > 1:
                # DÃ¹ng NoteGrid cho nhiá»u ghi chÃº
                notes_data = []
                for note in text_notes:
                    notes_data.append({
                        "doc_id": note["doc_id"],
                        "content": note["content"],
                        "timestamp": note["timestamp"]
                    })
                
                el = cl.CustomElement(
                    name="NoteGrid",
                    props={"title": f"ðŸ“ Ghi ChÃº ({len(text_notes)})", "notes": notes_data},
                    display="inline",
                )
                await cl.Message(content="", elements=[el]).send()
                found_count += len(text_notes)
            else:
                # Hiá»ƒn thá»‹ ghi chÃº Ä‘Æ¡n láº» (cÅ©)
                note = text_notes[0]
                content = note["content"]
                doc_id = note["doc_id"]
                
                summary = content
                if len(summary) > 200 or "\n" in summary:
                    summary = (content.split('\n', 1)[0] or content).strip()[:200] + "..."
                
                msg = cl.Message(content=f"**Ghi chÃº:** {summary}\nâ€¢ ID: `{doc_id}`")
                msg.actions = [
                    cl.Action(
                        name="delete_note", 
                        payload={"doc_id": doc_id},
                        label="ðŸ—‘ï¸ XÃ³a"
                    ),
                    cl.Action(
                        name="edit_note",
                        payload={"doc_id": doc_id, "content": content},
                        label="âœï¸ Sá»­a"
                    ),
                    cl.Action(
                        name="show_note_detail",
                        payload={"doc_id": doc_id},
                        label="ðŸ‘ï¸ Chi tiáº¿t"
                    )
                ]
                await msg.send()
                found_count += 1
        
        # Hiá»ƒn thá»‹ files/images (giá»¯ nguyÃªn logic cÅ©)
        for doc_id, document_text, metadata in file_results:
            
            if not metadata: metadata = {}
            file_type = metadata.get("file_type", "text")
            
            msg = cl.Message(content="")
            
            edit_action = cl.Action(
                name="edit_item_placeholder",
                payload={"doc_id": doc_id},
                label="âœï¸ Sá»­a"
            )
            actions = []
            
            # (Logic Hiá»ƒn thá»‹ File/áº¢nh (V76) giá»¯ nguyÃªn)
            if file_type != "text":
                content = metadata.get("original_content")
                if not content:
                    msg.content = f"Lá»—i: {file_type} (ID: {doc_id}) thiáº¿u 'original_content' trong metadata."
                    await msg.send()
                    continue
                try:
                    path_match = re.search(r"path=([^|]+)", content)
                    name_match = re.search(r"name=([^|]+)", content)
                    note_match = re.search(r"note=([^|]+)", content)
                    if not path_match: continue
                    
                    full_path = path_match.group(1).strip()
                    saved_name = os.path.basename(full_path)
                    safe_href = f"/public/files/{saved_name}"
                    
                    goc_name = name_match.group(1).strip() if name_match else "N/A"
                    goc_note = note_match.group(1).strip() if note_match else "(khÃ´ng ghi chÃº)"
                    safe_name = html.escape(goc_name)
                    
                    display_content = ""
                    if file_type == 'image':
                        display_content = f"**{safe_name}** [IMAGE]\n![{safe_name}]({safe_href})"
                    else:
                        display_content = f"**[{safe_name}]({safe_href})** [{file_type.upper()}]"
                    
                    msg.content = f"{display_content}\nâ€¢ Ghi chÃº: *{goc_note}*\nâ€¢ ID: `{doc_id}`"
                    actions = [
                        cl.Action(
                            name="delete_file",
                            payload={"doc_id": doc_id, "file_path": full_path, "message_id": msg.id},
                            label="ðŸ—‘ï¸ XÃ³a File"
                        ),
                        edit_action
                    ]
                except Exception as e_file:
                    msg.content = f"Lá»—i parse file: {e_file}"
            
            # Gá»­i tin nháº¯n file/image
            msg.actions = actions
            await msg.send()
            found_count += 1

        return found_count
        
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i display_interactive_list: {e}").send()
        return 0
    
    
@cl.action_callback("edit_item_placeholder")
async def _on_edit_item_placeholder(action: cl.Action):
    """(Má»šI V61) Placeholder cho tÃ­nh nÄƒng "Sá»­a"."""
    await cl.Message(
        content="â„¹ï¸ TÃ­nh nÄƒng 'Sá»­a' (Edit) Ä‘ang Ä‘Æ°á»£c phÃ¡t triá»ƒn. "
                "Hiá»‡n táº¡i, báº¡n cÃ³ thá»ƒ 'XÃ³a' vÃ  upload/lÆ°u láº¡i."
    ).send()
    
@cl.action_callback("show_category_items")
async def _on_show_category_items(action: cl.Action):
    """(Sá»¬A Lá»–I - V103) Gá»i hoi_thong_tin trá»±c tiáº¿p vá»›i fact_key filter."""
    try:
        fact_key = action.payload.get("fact_key")
        fact_label = action.payload.get("fact_label", fact_key)
        
        print(f"[show_category_items] Nháº­n Ä‘Æ°á»£c: fact_key='{fact_key}', fact_label='{fact_label}'")
        
        if not fact_key:
             await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c fact_key.").send()
             return
        
        # TÃ¬m tool hoi_thong_tin trong agent
        main_agent = cl.user_session.get("main_agent")
        if not main_agent:
            await cl.Message(content="âŒ Lá»—i: Máº¥t Main Agent. Vui lÃ²ng F5.").send()
            return
        
        # Láº¥y tool hoi_thong_tin tá»« agent
        hoi_thong_tin_tool = None
        for tool in main_agent.tools:
            if tool.name == "hoi_thong_tin":
                hoi_thong_tin_tool = tool
                break
        
        if not hoi_thong_tin_tool:
            await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y tool hoi_thong_tin.").send()
            return
        
        # LÆ¯U fact_key vÃ o session Ä‘á»ƒ hoi_thong_tin sá»­ dá»¥ng
        cl.user_session.set("temp_fact_key_filter", fact_key)
        
        # Query Ä‘Æ¡n giáº£n: chá»‰ cáº§n "xem ds" lÃ  Ä‘á»§ (vÃ¬ Ä‘Ã£ cÃ³ fact_key filter)
        query = "xem ds file anh"
        
        await cl.Message(content=f"ðŸ“ Äang táº£i file/áº£nh trong danh má»¥c **{fact_label}**...").send()
        
        try:
            # Gá»i trá»±c tiáº¿p tool (khÃ´ng qua agent Ä‘á»ƒ trÃ¡nh nháº§m láº«n)
            result = await hoi_thong_tin_tool.ainvoke({"cau_hoi": query})
            
            # Chá»‰ hiá»ƒn thá»‹ message náº¿u cÃ³ lá»—i (ImageGrid/FileGrid Ä‘Ã£ Ä‘Æ°á»£c hiá»ƒn thá»‹)
            if result and isinstance(result, str) and ("âŒ" in result or "â„¹ï¸" in result):
                await cl.Message(content=result).send()
        except Exception as e:
            await cl.Message(content=f"âŒ Lá»—i khi táº£i danh má»¥c: {e}").send()
        finally:
            # XÃ“A fact_key filter sau khi dÃ¹ng xong
            cl.user_session.set("temp_fact_key_filter", None)
            
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i _on_show_category_items: {e}").send()
            
async def ui_show_all_memory():
    """(Má»šI) Hiá»ƒn thá»‹ táº¥t cáº£ ghi chÃº (trá»« file/image) vá»›i nÃºt xÃ³a - CHá»ˆ Láº¤Y MASTER."""
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return
    
    # Pháº£i cháº¡y sync - Láº¥y táº¥t cáº£ text, sau Ä‘Ã³ lá»c chunk
    def _get_docs_sync():
        return _vectorstore_get(vectorstore, 
            where={"file_type": "text"},
            include=["documents", "metadatas", "ids"]  # PHáº¢I BAO Gá»’M "ids"!
        )
    
    raw_data = await asyncio.to_thread(_get_docs_sync)
    
    all_ids = decode_utf8_safe(raw_data.get("ids", []))
    all_docs = decode_utf8_safe(raw_data.get("documents", []))
    all_metadatas = raw_data.get("metadatas", [])
    
    # DEBUG: Kiá»ƒm tra ids
    print(f"[DEBUG ui_show_all_memory] Retrieved {len(all_ids)} ids, {len(all_docs)} docs, {len(all_metadatas)} metadatas")
    if all_ids:
        print(f"[DEBUG ui_show_all_memory] First 3 ids: {all_ids[:3]}")
    else:
        print(f"[DEBUG ui_show_all_memory] âš ï¸ WARNING: No IDs returned!")
    
    # Lá»c bá» chunks (kiá»ƒm tra cáº£ metadata vÃ  content)
    ids, docs, metadatas = [], [], []
    for i, (doc_id, doc, meta) in enumerate(zip(all_ids, all_docs, all_metadatas)):
        entry_type = meta.get("entry_type", "")
        
        # Bá»Ž QUA CHUNKS - Kiá»ƒm tra cáº£ metadata VÃ€ content
        is_chunk = (
            entry_type in ["file_chunk", "search_chunk"] or 
            "[Ná»˜I DUNG CHUNK]" in doc or 
            doc.startswith("TrÃ­ch tá»« tÃ i liá»‡u:")
        )
        
        if not is_chunk:
            ids.append(doc_id)
            docs.append(doc)
            metadatas.append(meta)
    
    if not docs:
        await cl.Message(content="ðŸ“­ Bá»™ nhá»› Ä‘ang trá»‘ng. ChÆ°a lÆ°u gÃ¬ cáº£.").send()
        return

    notes_found = 0
    await cl.Message(content="ðŸ“ **CÃ¡c ghi chÃº Ä‘Ã£ lÆ°u (VÄƒn báº£n - Má»›i nháº¥t lÃªn Ä‘áº§u):**").send()
    
    # Sáº¯p xáº¿p theo timestamp (náº¿u function helper cÃ³ sáºµn)
    try:
        sorted_results = _helper_sort_results_by_timestamp(ids, docs, metadatas)
    except:
        # Fallback: khÃ´ng sort
        sorted_results = list(zip(ids, docs, metadatas))
    
    for doc_id, content, metadata in sorted_results:
        # DEBUG: Kiá»ƒm tra doc_id
        print(f"[DEBUG ui_show_all_memory] doc_id='{doc_id}' (type: {type(doc_id)}), content preview: {content[:50] if content else 'EMPTY'}...")
        
        if not content: continue
        
        # --- Bá»˜ Lá»ŒC Äáº¦Y Äá»¦ ---
        if content.startswith("[FILE]") or \
           content.startswith("[IMAGE]") or \
           content.startswith("[REMINDER_") or \
           content.startswith("[ERROR_PROCESSING_FILE]") or \
           content.startswith("[FILE_UNSUPPORTED]") or \
           content.startswith("TrÃ­ch tá»« tÃ i liá»‡u:") or \
           content.startswith("FACT:"):
            print(f"[DEBUG ui_show_all_memory] Filtered out: {content[:50]}...")
            continue
        
        notes_found += 1
        
        print(f"[DEBUG ui_show_all_memory] Creating action with doc_id='{doc_id}'")
        
        # --- Sá»¬A Lá»–I UI (DÃ™NG POPUP) ---
        
        # 1. Táº¡o tin nháº¯n (chÆ°a gá»­i)
        msg = cl.Message(content="") 
        
        # 2. NÃºt XÃ³a (LuÃ´n cÃ³)
        actions = [
            cl.Action(
                name="delete_note", 
                payload={"doc_id": str(doc_id)},  # Ensure string
                label="ðŸ—‘ï¸ XÃ³a"
            )
        ]
        
        # ðŸ” ThÃªm nÃºt debug xem chunks (chá»‰ cho parent_doc)
        entry_type = metadata.get("entry_type", "")
        if entry_type == "parent_doc":
            actions.append(
                cl.Action(
                    name="show_chunks_debug",
                    payload={"doc_id": doc_id},
                    label="ðŸ” Xem chunks"
                )
            )
        
        # 3. Logic hiá»ƒn thá»‹ (Ngáº¯n / DÃ i)
        # (Äáº·t 150 kÃ½ tá»±, hoáº·c náº¿u cÃ³ xuá»‘ng dÃ²ng)
        if len(content) > 150 or "\n" in content:
            # GHI CHÃš DÃ€I: Hiá»ƒn thá»‹ tÃ³m táº¯t vÃ  thÃªm nÃºt "Xem chi tiáº¿t"
            summary = "â€¢ " + (content.split('\n', 1)[0] or content).strip()[:150] + "..."
            msg.content = summary
            
            # ThÃªm nÃºt Má»šI Ä‘á»ƒ má»Ÿ Popup
            actions.append(
                cl.Action(
                    name="show_note_detail", # Gá»i callback má»›i
                    payload={"doc_id": doc_id},    # Chá»‰ cáº§n doc_id
                    label="ðŸ“„ Xem chi tiáº¿t"
                )
            )
        else:
            # GHI CHÃš NGáº®N: Hiá»ƒn thá»‹ Ä‘áº§y Ä‘á»§
            msg.content = f"â€¢ {content}"

        # 4. GÃ¡n action vÃ  gá»­i
        msg.actions = actions # <-- Äáº£m báº£o Ä‘Ã¢y lÃ  'actions' (khÃ´ng pháº£i 'actionsds')
        await msg.send()
        # --- Káº¾T THÃšC Sá»¬A Lá»–I UI ---

    if notes_found == 0:
         await cl.Message(content="ðŸ“­ KhÃ´ng tÃ¬m tháº¥y ghi chÃº vÄƒn báº£n nÃ o (chá»‰ cÃ³ file/lá»‹ch nháº¯c).").send()
# --- Helper: Broadcaster/Poller (Tá»•ng Ä‘Ã i/ThuÃª bao) ---
async def global_broadcaster_poller():
    """(Má»šI) HÃ€M Tá»”NG ÄÃ€I - Cháº¡y 1 láº§n duy nháº¥t."""
    print("âœ… [Tá»•ng Ä‘Ã i] Global Broadcaster Ä‘Ã£ khá»Ÿi Ä‘á»™ng.")
    # PhÃ¡t cÃ¡c tin nháº¯n pending náº¿u cÃ³
    global PENDING_BROADCASTS
    if PENDING_BROADCASTS and GLOBAL_MESSAGE_QUEUE:
        for pending in PENDING_BROADCASTS:
            await GLOBAL_MESSAGE_QUEUE.put(pending)
        print(f"[Tá»•ng Ä‘Ã i] ðŸ“¤ ÄÃ£ náº¡p {len(PENDING_BROADCASTS)} tin nháº¯n pending vÃ o queue.")
        PENDING_BROADCASTS = []
    while True:
        try:
            if GLOBAL_MESSAGE_QUEUE is None:
                await asyncio.sleep(2)
                continue

            msg_data = await GLOBAL_MESSAGE_QUEUE.get()
            
            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (User-based) ðŸš€ ---
            target_user_id_raw = msg_data.get("target_user_id")
            if not target_user_id_raw:
                print("âš ï¸ [Tá»•ng Ä‘Ã i] Nháº­n Ä‘Æ°á»£c tin nháº¯n nhÆ°ng khÃ´ng cÃ³ target_user_id. Bá» qua.")
                GLOBAL_MESSAGE_QUEUE.task_done()
                continue
                
            target_user_id = target_user_id_raw.lower()
            print(f"[Tá»•ng Ä‘Ã i] Nháº­n Ä‘Æ°á»£c tin nháº¯n cho USER: {target_user_id_raw}.")

            # Láº¥y Táº¤T Cáº¢ cÃ¡c queue (táº¥t cáº£ cÃ¡c tab) cá»§a user Ä‘Ã³
            queues_for_user = ACTIVE_SESSION_QUEUES.get(target_user_id, [])
            
            if queues_for_user:
                print(f"[Tá»•ng Ä‘Ã i] Äang phÃ¡t cho {len(queues_for_user)} tab cá»§a user {target_user_id_raw}...")
                for target_queue in queues_for_user:
                    if target_queue:
                        await target_queue.put(msg_data)
            else:
                print(f"â³ [Tá»•ng Ä‘Ã i] User {target_user_id_raw} offline, lÆ°u tin nháº¯n Ä‘á»ƒ gá»­i sau.")
                try:
                    await store_pending_message(target_user_id, msg_data)
                except Exception as e:
                    print(f"âŒ [Tá»•ng Ä‘Ã i] Lá»—i lÆ°u pending message: {e}")
            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
            
            GLOBAL_MESSAGE_QUEUE.task_done()
            
        except asyncio.CancelledError:
            print("[Tá»•ng Ä‘Ã i] ÄÃ£ dá»«ng.")
            break
        except Exception as e:
            print(f"[Tá»•ng Ä‘Ã i/ERROR] Bá»‹ lá»—i: {e}")
            await asyncio.sleep(2)

async def task_notification_poller():
    """
    (Má»šI) HÃ€M TASK NOTIFICATION POLLER - Äá»c notification_queue vÃ  gá»­i Ä‘áº¿n users.
    Cháº¡y 1 láº§n duy nháº¥t cho toÃ n há»‡ thá»‘ng.
    """
    global TASK_ACK_STATUS
    print("âœ… [Task Notification] Task Notification Poller Ä‘Ã£ khá»Ÿi Ä‘á»™ng.")
    
    # Path to user database containing notification_queue
    user_db_path = os.path.join(BASE_DIR, "user_data", "users.sqlite")
    
    # Track notifications Ä‘Ã£ log "queued" Ä‘á»ƒ trÃ¡nh spam log
    _logged_queued = set()
    
    # Initialize notification_queue table if not exists
    try:
        conn = sqlite3.connect(user_db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                task_id INTEGER NOT NULL,
                task_title TEXT NOT NULL,
                task_description TEXT,
                notification_type TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                sent INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()
        print("âœ… [Task Notification] notification_queue table initialized.")
    except Exception as e:
        print(f"âŒ [Task Notification] Error initializing table: {e}")
    
    while True:
        try:
            await asyncio.sleep(5)  # Poll every 5 seconds
            
            # Query pending notifications
            conn = sqlite3.connect(user_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, user_email, task_id, task_title, task_description, notification_type, created_at
                FROM notification_queue
                WHERE sent = 0
                ORDER BY created_at ASC
                LIMIT 50
            """)
            
            notifications = cursor.fetchall()
            
            if notifications:
                # Chá»‰ log tá»•ng sá»‘ náº¿u cÃ³ notification má»›i (chÆ°a tá»«ng log)
                new_count = sum(1 for n in notifications if n['id'] not in _logged_queued)
                if new_count > 0:
                    print(f"[Task Notification] Found {new_count} new pending notifications.")
            
            for notif in notifications:
                notif_id = notif['id']
                notif_dict = dict(notif)
                user_email = (notif_dict.get('user_email') or '').lower()

                queues_for_user = ACTIVE_SESSION_QUEUES.get(user_email, [])
                status = await _dispatch_task_notification(notif_dict, queues_for_user)

                if status == "sent":
                    cursor.execute("UPDATE notification_queue SET sent = 1 WHERE id = ?", (notif_id,))
                    conn.commit()
                    print(f"âœ… [Task Notification] Notification #{notif_id} marked as sent.")
                    _logged_queued.discard(notif_id)  # XÃ³a khá»i set vÃ¬ Ä‘Ã£ gá»­i xong
                elif status == "acked":
                    cursor.execute("UPDATE notification_queue SET sent = 1 WHERE id = ?", (notif_id,))
                    conn.commit()
                    print(f"â­ï¸ [Task Notification] Task #{notif_dict.get('task_id')} Ä‘Ã£ ACK bá»Ÿi {user_email}, bá» qua notification #{notif_id}")
                    _logged_queued.discard(notif_id)
                elif status == "queued":
                    # Chá»‰ log láº§n Ä‘áº§u tiÃªn
                    if notif_id not in _logged_queued:
                        print(f"â³ [Task Notification] User {user_email} not online, notification #{notif_id} queued (will retry on login).")
                        _logged_queued.add(notif_id)
                else:
                    print(f"âš ï¸ [Task Notification] Could not deliver notification #{notif_id} (status={status}).")
            
            conn.close()
            
        except asyncio.CancelledError:
            print("[Task Notification] ÄÃ£ dá»«ng.")
            break
        except Exception as e:
            print(f"[Task Notification/ERROR] Bá»‹ lá»—i: {e}")
            traceback.print_exc()
            await asyncio.sleep(5)

async def session_receiver_poller():
    """(Má»šI) HÃ€M THUÃŠ BAO - Cháº¡y 1 láº§n cho Má»–I TAB."""
    
    print("[DEBUG Poller] session_receiver_poller() Ä‘Æ°á»£c gá»i!")
    
    # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (User-based) ðŸš€ ---
    my_queue = asyncio.Queue()
    user_id_raw = cl.user_session.get("user_id_str", None)
    user_id_str = user_id_raw.lower() if user_id_raw else None
    
    print(f"[DEBUG Poller] Láº¥y user_id_str tá»« session: {user_id_raw}")
    
    if not user_id_str:
        print("âŒ [ThuÃª bao] Lá»–I NGHIÃŠM TRá»ŒNG: KhÃ´ng tÃ¬m tháº¥y user_id_str khi báº¯t Ä‘áº§u poller.")
        return

    # Chuáº©n hÃ³a láº¡i trong session Ä‘á»ƒ cÃ¡c logic khÃ¡c dÃ¹ng Ä‘á»“ng nháº¥t
    cl.user_session.set("user_id_str", user_id_str)

    try:
        # Äáº£m báº£o user cÃ³ 1 list trong dict
        if user_id_str not in ACTIVE_SESSION_QUEUES:
            ACTIVE_SESSION_QUEUES[user_id_str] = []
            
        # ThÃªm queue (tab) nÃ y vÃ o danh sÃ¡ch cá»§a user
        ACTIVE_SESSION_QUEUES[user_id_str].append(my_queue)
        print(f"âœ… [ThuÃª bao] ÄÃ£ ÄÄ‚NG KÃ cho User {user_id_raw} (Tá»•ng sá»‘ tab: {len(ACTIVE_SESSION_QUEUES[user_id_str])})")

        # Gá»­i láº¡i cÃ¡c tin nháº¯n pending (náº¿u cÃ³)
        try:
            await deliver_pending_messages(user_id_str)
        except Exception as e:
            print(f"âŒ [ThuÃª bao] Lá»—i gá»­i pending messages: {e}")

        # VÃ  cÃ¡c notification task cÃ²n tá»“n
        try:
            await deliver_pending_task_notifications(user_id_str)
        except Exception as e:
            print(f"âŒ [ThuÃª bao] Lá»—i gá»­i pending task notifications: {e}")
        
        while True:
            msg_data = await my_queue.get()
            print(f"[ThuÃª bao] {user_id_raw} Ä‘Ã£ nháº­n Ä‘Æ°á»£c tin nháº¯n.")
            content = msg_data.get("content", "")
            actions_data = msg_data.get("actions")
            
            # Convert actions if present
            actions = None
            if actions_data:
                actions = []
                for act in actions_data:
                    try:
                        action_name = (act.get("name") or "").strip()
                        payload = act.get("payload") or {}

                        # Normalize known dynamic action names to registered callbacks
                        if action_name.startswith("ack_task_"):
                            last_part = action_name.split("_")[-1]
                            if "task_id" not in payload and last_part.isdigit():
                                payload["task_id"] = int(last_part)
                            action_name = "ack_task"
                        elif action_name.startswith("select_user_"):
                            action_name = "select_user"
                        elif action_name.startswith("edit_task_"):
                            last_part = action_name.split("_")[-1]
                            if "task_id" not in payload and last_part.isdigit():
                                payload["task_id"] = int(last_part)
                            action_name = "edit_task"

                        actions.append(
                            cl.Action(
                                name=action_name or "action",
                                label=act.get("label", ""),
                                payload=payload,
                                tooltip=act.get("tooltip", ""),
                                icon=act.get("icon")
                            )
                        )
                    except Exception as e:
                        print(f"[ThuÃª bao] Lá»—i táº¡o action: {e}")
            
            await cl.Message(
                author=msg_data.get("author", "Bot"),
                content=content,
                actions=actions
            ).send()
            
            my_queue.task_done()
            
    except asyncio.CancelledError:
        print(f"[ThuÃª bao] {user_id_raw} Ä‘Ã£ dá»«ng.")
    except Exception as e:
        print(f"[ThuÃª bao/ERROR] {user_id_str} bá»‹ lá»—i: {e}")
    finally:
        # XÃ³a queue (tab) nÃ y khá»i danh sÃ¡ch cá»§a user
        if user_id_str in ACTIVE_SESSION_QUEUES:
            if my_queue in ACTIVE_SESSION_QUEUES[user_id_str]:
                ACTIVE_SESSION_QUEUES[user_id_str].remove(my_queue)
                print(f"[ThuÃª bao] ÄÃ£ Há»¦Y ÄÄ‚NG KÃ cho User {user_id_raw} (CÃ²n láº¡i: {len(ACTIVE_SESSION_QUEUES[user_id_str])} tab)")
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---

# --- Helper: Quyá»n thÃ´ng bÃ¡o (Browser) ---
async def ensure_notification_permission():
    js = r"""
(async () => {
  try {
    if (!('Notification' in window)) return 'no-support';
    if (Notification.permission === 'granted') return 'granted';
    const r = await Notification.requestPermission();
    return r;
  } catch (e) { return 'error:' + String(e); }
})();
"""
    try:
        res = await cl.run_js(js)
        print("[Notify] permission =", res)
    except Exception as e:
        print("[Notify] request permission error:", e)

# =========================================================
# ðŸš€ Äá»ŠNH NGHÄ¨A CLASS AGENT TÃ™Y CHá»ˆNH
# =========================================================
# (HÃ€M ÄÃƒ Sá»¬A - khoáº£ng dÃ²ng 1445)
'''
class CleanAgentExecutor(AgentExecutor):
    """
    (Sá»¬A Láº I) AgentExecutor tÃ¹y chá»‰nh: chá»‰ cháº¡y 1 vÃ²ng vÃ  tráº£ vá»
    káº¿t quáº£ thÃ´ (Observation) tá»« tool, khÃ´ng cho LLM nÃ³i thÃªm.
    """
    async def ainvoke(self, input_data: dict, **kwargs):
        # (Sá»¬A Lá»–I: ThÃªm láº¡i max_iterations Ä‘á»ƒ Dá»ªNG VÃ’NG Láº¶P VÃ” Háº N)
        # Gá»™p kwargs Ä‘á»ƒ Ä‘áº£m báº£o max_iterations Ä‘Æ°á»£c set
        merged_kwargs = {"max_iterations": 2, **kwargs}
        
        result = await super().ainvoke(input_data, **merged_kwargs) # <-- Sá»¬A DÃ’NG NÃ€Y
        steps = result.get("intermediate_steps") or []
        
        # Sá»­a lá»—i logic: LuÃ´n Æ°u tiÃªn káº¿t quáº£ tool (obs) náº¿u cÃ³
        if steps and isinstance(steps[-1], tuple) and len(steps[-1]) > 1:
            obs = steps[-1][1] 
            if isinstance(obs, str) and obs.strip():
                return {"output": obs.strip()} 
        return {"output": result.get("output", "âš ï¸ KhÃ´ng cÃ³ pháº£n há»“i.")}
'''
# =========================================================
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 1630)

def _sync_users_from_api_sync_impl():
    """
    (IMPLEMENTATION) (SYNC) Worker (ÄÃƒ Cáº¬P NHáº¬T)
    ÄÆ°á»£c gá»i qua scheduler_jobs._sync_users_from_api_sync() wrapper
    (Sá»¬A Lá»–I: ThÃªm logic Ä‘á»“ng bá»™ cá»™t 'name'.)
    """
    print("ðŸ”„ [Sync] Báº¯t Ä‘áº§u phiÃªn Ä‘á»“ng bá»™ user (cÃ³ check admin, active, name)...")
    
    # 1. Gá»i API (blocking)
    try:
        api_users_list = _call_get_users_api()
        if not api_users_list or not isinstance(api_users_list, list):
            print("âš ï¸ [Sync] API khÃ´ng tráº£ vá» danh sÃ¡ch user há»£p lá»‡. Bá» qua.")
            return
        print(f"âœ… [Sync] API tráº£ vá» {len(api_users_list)} users.")
    except Exception as e:
        print(f"âŒ [Sync] KhÃ´ng thá»ƒ láº¥y user tá»« API: {e}. Dá»«ng Ä‘á»“ng bá»™.")
        return

    created = 0
    updated = 0
    skipped = 0
    invalid = 0 
    conn = None
    
    try:
        # 2. Má»Ÿ káº¿t ná»‘i CSDL
        conn = _get_user_db_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 3. Láº¥y Táº¤T Cáº¢ user local vÃ o bá»™ nhá»›
        # (Sá»¬A) ThÃªm 'name' vÃ o select
        cursor.execute("SELECT email, password_hash, is_admin, is_active, name FROM users")
        local_users = {
            row['email'].lower(): {
                "hash": row['password_hash'], 
                "is_admin": row['is_admin'],
                "is_active": row['is_active'],
                "name": row['name'] # <-- THÃŠM VÃ€O
            } for row in cursor.fetchall()
        }

        # 4. Duyá»‡t qua danh sÃ¡ch API
        for api_user in api_users_list:
            
            # 4.1. Äá»c Ä‘Ãºng key tá»« API
            email = api_user.get('email')
            api_plain_password = api_user.get('password_hash') 
            api_admin_val = str(api_user.get('is_admin')).lower() 
            api_active_val = str(api_user.get('is_active')).lower()
            
            # --- ðŸš€ Báº®T Äáº¦U THÃŠM LOGIC NAME ðŸš€ ---
            # Thá»­ láº¥y 'full_name' trÆ°á»›c, náº¿u khÃ´ng cÃ³ thÃ¬ thá»­ 'name'
            api_name = api_user.get('full_name') or api_user.get('name') or ""
            # --- ðŸš€ Káº¾T THÃšC LOGIC NAME ðŸš€ ---
            
            is_admin_flag = 1 if api_admin_val in ("1", "true") else 0
            is_active_flag = 1 if api_active_val in ("1", "true") else 0

            # 4.2. Kiá»ƒm tra
            if not email or not api_plain_password:
                invalid += 1
                continue
             
            email_low = email.lower() 
            
            if email_low not in local_users:
                # 4.3. Táº O Má»šI (Sá»¬A: ThÃªm 'name')
                new_hashed_pw = generate_password_hash(api_plain_password)
                
                cursor.execute(
                    "INSERT INTO users (email, password_hash, is_admin, is_active, name) VALUES (?, ?, ?, ?, ?)", 
                    (email_low, new_hashed_pw, is_admin_flag, is_active_flag, api_name) # <-- THÃŠM 'api_name'
                )
                created += 1
                
                local_users[email_low] = {
                    "hash": new_hashed_pw, 
                    "is_admin": is_admin_flag, 
                    "is_active": is_active_flag,
                    "name": api_name # <-- THÃŠM VÃ€O
                }
                
            else:
                # 4.4. KIá»‚M TRA UPDATE (Sá»¬A: ThÃªm 'name_changed')
                local_data = local_users[email_low]
                local_hash = local_data["hash"]
                local_is_admin = local_data["is_admin"]
                local_is_active = local_data["is_active"]
                local_name = local_data["name"] # <-- THÃŠM VÃ€O
                
                password_changed = not check_password_hash(local_hash, api_plain_password) 
                admin_changed = (local_is_admin != is_admin_flag)
                active_changed = (local_is_active != is_active_flag)
                name_changed = (local_name != api_name) # <-- THÃŠM VÃ€O

                if password_changed or admin_changed or active_changed or name_changed: # <-- Sá»¬A
                    
                    new_hashed_pw = generate_password_hash(api_plain_password) if password_changed else local_hash
                    
                    cursor.execute(
                        "UPDATE users SET password_hash = ?, is_admin = ?, is_active = ?, name = ? WHERE email = ?", # <-- Sá»¬A
                        (new_hashed_pw, is_admin_flag, is_active_flag, api_name, email_low) # <-- Sá»¬A
                    )
                    updated += 1
                else:
                    skipped += 1

        # 5. Commit
        conn.commit()
        print(f"âœ… [Sync] Äá»“ng bá»™ hoÃ n táº¥t: {created} táº¡o má»›i, {updated} cáº­p nháº­t (pass/admin/active/name), {skipped} bá» qua, {invalid} API khÃ´ng há»£p lá»‡.")

    except Exception as e:
        print(f"âŒ [Sync] Lá»—i CSDL khi Ä‘ang Ä‘á»“ng bá»™: {e}")
        import traceback
        traceback.print_exc() 
        if conn: conn.rollback()
    finally:
        if conn: conn.close()

# === INJECT CALLBACKS TO SCHEDULER_JOBS ===
# Inject function references sau khi Táº¤T Cáº¢ _impl functions Ä‘Ã£ Ä‘Æ°á»£c define
scheduler_jobs.set_callbacks(
    do_push_fn=_do_push_impl,
    sync_users_fn=_sync_users_from_api_sync_impl,
    first_fire_fn=_first_fire_escalation_job_impl,
    push_task_fn=_push_task_notification_impl,
    tick_fn=_tick_job_sync_impl
)
# === END INJECT ===

# === FIREBASE ADMIN INITIALIZATION ===
try:
    cred = credentials.Certificate("firebase-admin-key.json")
    firebase_admin.initialize_app(cred)
    print("âœ… [Firebase] Firebase Admin SDK initialized")
except Exception as e:
    print(f"âš ï¸ [Firebase] Init error: {e}")

init_user_db()
# =========================================================
async def ui_show_active_reminders():
    items = list_active_reminders()
    if not items:
        await cl.Message(content="ðŸ“­ Hiá»‡n khÃ´ng cÃ³ lá»‹ch nháº¯c nÃ o Ä‘ang hoáº¡t Ä‘á»™ng.").send()
        return
    await cl.Message(content="ðŸ“… **CÃ¡c lá»‹ch nháº¯c Ä‘ang hoáº¡t Ä‘á»™ng:**").send()
    for it in items:
        esc = " â€¢ ðŸ” *Ä‘ang leo thang*" if it["escalation_active"] else ""
        nr = it["next_run"] or "â€”"
        body = (
            f"**{it['text']}**\n"
            f"â€¢ loáº¡i: *{it['kind']}*{esc}\n"
            f"â€¢ cháº¡y tiáº¿p: `{nr}`\n"
            f"â€¢ job_id: `{it['id']}`"
        )
        actions = [
                cl.Action(
                    name="delete_reminder",
                    payload={"job_id": it["id"], "session_id": it["session_id"]},
                    label="ðŸ—‘ï¸ Há»§y lá»‹ch nÃ y"
                )
            ]
        await cl.Message(content=body, actions=actions).send()

# (TÃ¬m hÃ m ui_show_active_files vÃ  THAY THáº¾ báº±ng hÃ m nÃ y)
async def ui_show_active_files():
    """
    Sá»¬A Lá»–I TREO (8): DÃ¹ng cl.run_sync cho list_active_files
    (Sá»¬A Lá»–I 2: Hiá»ƒn thá»‹ tÃªn file cho áº£nh)
    (Sá»¬A Lá»–I 3: NhÃ³m file theo fact_key vá»›i fact_label tiáº¿ng Viá»‡t)
    """
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return
        
    items = await asyncio.to_thread(list_active_files, vectorstore)
    
    if not items:
        await cl.Message(content="ðŸ“­ Bá»™ nhá»› file cá»§a báº¡n Ä‘ang trá»‘ng.").send()
        return

    # PhÃ¢n loáº¡i: áº£nh riÃªng, file riÃªng
    images_list = [it for it in items if it['type'] == '[IMAGE]']
    files_list = [it for it in items if it['type'] != '[IMAGE]']
    
    await cl.Message(content=f"ðŸ—‚ï¸ **My Drive** â€¢ {len(images_list)} áº£nh â€¢ {len(files_list)} file").send()
    
    # Hiá»ƒn thá»‹ áº£nh dáº¡ng Google Drive grid
    if images_list:
        # Chuáº©n bá»‹ dá»¯ liá»‡u cho ImageGrid
        images_data = []
        valid_images = []
        
        for it in images_list:
            # Skip náº¿u file khÃ´ng tá»“n táº¡i trÃªn disk
            if not os.path.exists(it['file_path']):
                print(f"[WARNING] File khÃ´ng tá»“n táº¡i, skip: {it['file_path']}")
                continue
                
            safe_href = f"/public/files/{it['saved_name']}"
            images_data.append({
                "name": it['original_name'],
                "note": it['note'],
                "url": safe_href,
                "path": it['file_path'],
                "doc_id": it['doc_id'],
                "file_path": it['file_path']
            })
            valid_images.append(it)
        
        # Gá»­i ImageGrid vá»›i nÃºt xÃ³a API
        el = cl.CustomElement(
            name="ImageGrid",
            props={"title": f"ðŸ“¸ áº¢nh ({len(valid_images)})", "images": images_data, "showActions": False},
            display="inline",
        )
        await cl.Message(content="", elements=[el]).send()
    
    # Hiá»ƒn thá»‹ file theo fact_key (nhÃ³m thÃ nh albums)
    if files_list:
        from collections import defaultdict
        files_by_fact_key = defaultdict(list)
        
        # NhÃ³m file theo fact_key
        for it in files_list:
            # Skip náº¿u file khÃ´ng tá»“n táº¡i
            if not os.path.exists(it['file_path']):
                print(f"[WARNING] File khÃ´ng tá»“n táº¡i, skip: {it['file_path']}")
                continue
            
            fact_key = it.get('fact_key', 'other')
            files_by_fact_key[fact_key].append(it)
        
        # Hiá»ƒn thá»‹ tá»«ng album (fact_key group)
        for fact_key, files_in_group in files_by_fact_key.items():
            # Chuáº©n bá»‹ dá»¯ liá»‡u cho FileGrid
            files_data = []
            for it in files_in_group:
                safe_href = f"/public/files/{it['saved_name']}"
                files_data.append({
                    "name": it['original_name'],
                    "note": it['note'],
                    "type": it['type'],
                    "url": safe_href,
                    "doc_id": it['doc_id'],
                    "file_path": it['file_path']
                })
            
            # Láº¥y fact_label tiáº¿ng Viá»‡t
            fact_label = it.get('fact_label', fact_key.replace("_", " ").title())
            actual_count = len(files_data)
            
            # Bá» qua náº¿u khÃ´ng cÃ³ file nÃ o sau khi filter
            if actual_count == 0:
                continue
            
            # Hiá»ƒn thá»‹ FileGrid cho album nÃ y
            el = cl.CustomElement(
                name="FileGrid",
                props={
                    "title": f"ðŸ“ {fact_label} ({actual_count} file{'s' if actual_count > 1 else ''})",
                    "files": files_data,
                    "showActions": False
                },
                display="inline",
            )
            await cl.Message(content="", elements=[el]).send()
        
@cl.action_callback("delete_reminder")
async def _on_delete_reminder(action: cl.Action):
    data = action.payload
    if not data:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c payload khi há»§y lá»‹ch.").send()
        return
    job_id = data.get("job_id")
    sess   = data.get("session_id")
    ok, msg = remove_reminder(job_id, sess)
    await cl.Message(content=msg).send()

# (TÃ¬m hÃ m _on_delete_file vÃ  THAY THáº¾ báº±ng hÃ m nÃ y)
@cl.action_callback("delete_file")
async def _on_delete_file(action: cl.Action): 
    """
    Sá»¬A Lá»–I TREO (9) & (10): DÃ¹ng cl.run_sync cho I/O (Chroma vÃ  os.remove)
    """
    vectorstore = cl.user_session.get("vectorstore")
    if not vectorstore:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore.").send()
        return

    data = action.payload 
    if not data:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c payload khi há»§y file.").send()
        return

    doc_id = data.get("doc_id")
    file_path = data.get("file_path") # ÄÆ°á»ng dáº«n trÃªn disk
    msg = ""

    try:
        # --- Sá»¬A Lá»–I TREO (9) ---
        await asyncio.to_thread(_vectorstore_delete, vectorstore, ids=[doc_id])
        msg += f"âœ… ÄÃ£ xÃ³a metadata: {doc_id}\n"
    except Exception as e:
        msg += f"âŒ Lá»—i xÃ³a metadata: {e}\n"
        
    try:
        if os.path.exists(file_path):
            # --- Sá»¬A Lá»–I TREO (10) ---
            await asyncio.to_thread(os.remove, file_path)
            msg += f"âœ… ÄÃ£ xÃ³a file: {file_path}"
        else:
            msg += f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y file trÃªn Ä‘Ä©a: {file_path}"
    except Exception as e:
        msg += f"âŒ Lá»—i xÃ³a file: {e}"

    await cl.Message(content=msg).send()

@cl.action_callback("search_in_notes")
async def _on_search_in_notes(action: cl.Action):
    """
    Khi ngÆ°á»i dÃ¹ng nháº¥n nÃºt "ðŸ” TÃ¬m thÃªm trong ghi chÃº"
    """
    query = action.payload.get("query") if action.payload else None
    if not query:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c query.").send()
        return
    
    await cl.Message(content=f"ðŸ”Ž Äang tÃ¬m trong **ghi chÃº** vá»›i cÃ¢u há»i: *{query}*...").send()
    
    # LÆ°u flag vÃ o session Ä‘á»ƒ hoi_thong_tin biáº¿t cáº§n search notes
    cl.user_session.set("search_notes_mode", True)
    cl.user_session.set("search_notes_query", query)
    
    # Gá»i agent Ä‘á»ƒ xá»­ lÃ½ (thay vÃ¬ gá»i hoi_thong_tin trá»±c tiáº¿p)
    main_agent = cl.user_session.get("main_agent")
    if not main_agent:
        await cl.Message(content="âŒ Lá»—i: Máº¥t Main Agent. Vui lÃ²ng F5.").send()
        cl.user_session.set("search_notes_mode", False)
        return
    
    try:
        payload = {"input": query}
        result = await main_agent.ainvoke(payload)
        
        # Láº¥y káº¿t quáº£ tá»« agent
        steps = result.get("intermediate_steps") or []
        if steps and isinstance(steps[-1], tuple) and len(steps[-1]) > 1:
            obs = steps[-1][1]
            ai_output = obs.strip() if isinstance(obs, str) and obs.strip() else str(obs)
        else:
            ai_output = result.get("output", "âš ï¸ KhÃ´ng cÃ³ pháº£n há»“i.")
        
        # Hiá»ƒn thá»‹ káº¿t quáº£ náº¿u cÃ³
        if ai_output and ai_output.strip() and ai_output.strip() != "âš ï¸ KhÃ´ng cÃ³ pháº£n há»“i.":
            await cl.Message(content=ai_output).send()
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i khi tÃ¬m trong ghi chÃº: {e}").send()
    finally:
        # Reset flag
        cl.user_session.set("search_notes_mode", False)
        cl.user_session.set("search_notes_query", None)

# (DÃ¡n Tool má»›i nÃ y vÃ o)

class SearchProductSchema(BaseModel):
    # (ÄÃ¢y lÃ  pháº§n "chá»‰ thá»‹" cho LLM biáº¿t pháº£i trÃ­ch xuáº¥t cÃ¡i gÃ¬)
    searchText: str = Field(..., description="TÃªn hoáº·c mÃ£ sáº£n pháº©m cáº§n tÃ¬m. VÃ­ dá»¥: 'mÃ¡y cáº¯t cá»' hoáº·c 'mÃ¡y cáº¯t cá» oshima w451'")

class SearchProductSchema(BaseModel):
    # (Schema cÅ©, chá»‰ láº¥y searchText)
    searchText: str = Field(..., description="TÃªn chung cá»§a sáº£n pháº©m cáº§n tÃ¬m. VÃ­ dá»¥: 'mÃ¡y cáº¯t cá»'")
# (DÃ¡n hÃ m Má»šI nÃ y vÃ o, ngay trÆ°á»›c searchlistproductnew)

def _get_detail_field(data: dict, key: str):
    """(Má»šI) Helper: Láº¥y data chi tiáº¿t, báº¥t ká»ƒ nÃ³ náº±m á»Ÿ root, 'data', hay 'message'."""
    if not data or not isinstance(data, dict):
        return None
    
    # 1. Thá»­ á»Ÿ Root
    val = data.get(key)
    if val: return val
    
    # 2. Thá»­ trong 'data'
    data_nested = data.get("data")
    if data_nested and isinstance(data_nested, dict):
        val = data_nested.get(key)
        if val: return val

    # 3. Thá»­ trong 'message'
    msg_nested = data.get("message")
    if msg_nested and isinstance(msg_nested, dict):
        val = msg_nested.get(key)
        if val: return val
        
    return None # KhÃ´ng tÃ¬m tháº¥y
@tool("searchlistproductnew", args_schema=SearchProductSchema)
async def searchlistproductnew(searchText: str) -> str:
    """
    (TOOL 1 - DANH SÃCH) Gá»i API 'searchlistproductnew'
    Tá»± Ä‘á»™ng láº·p qua cÃ¡c trang (pageNum) Ä‘á»ƒ láº¥y Táº¤T Cáº¢ sáº£n pháº©m
    vÃ  hiá»ƒn thá»‹ TOÃ€N Bá»˜ danh sÃ¡ch.
    """
    print(f"ðŸ“ž [SearchList] (Tool 1) Äang tÃ¬m danh sÃ¡ch chung cho: '{searchText}'")
    
    # 1. Kiá»ƒm tra URL
    if not SEARCH_API_URL:
        return "âŒ Lá»—i: Biáº¿n SEARCH_API_URL chÆ°a Ä‘Æ°á»£c khai bÃ¡o."

    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        return "âŒ Lá»—i: Máº¥t user_id_str. Vui lÃ²ng F5."
            
    # 2. VÃ²ng láº·p Pagination (DÃ¹ng 2 hÃ m global _call_api_sync vÃ  _parse_product_list)
    all_products = []
    pageNum = 1
    MAX_PAGES = 20 
    
    base_params = {
        "searchText": searchText, "user": user_id_str, "filterdata": "{}",
        "customer": "", "guest": "", "cartname": "", "minprice": 0,
        "maxprice": 9999999999, "sortBy": "", "listCheckedCategory": "",
        "listCheckedBrands": "", "listCheckItemGroupCrm": "", 
        "listCheckDocQuyen": "", "warehouse": "", "typeOrder": ""
    }

    print(f"ðŸ“ž [SearchList] Báº¯t Ä‘áº§u láº·p trang API cho: '{searchText}'")

    while pageNum <= MAX_PAGES:
        current_params = base_params.copy()
        current_params['pageNum'] = str(pageNum)
        
        api_data = await asyncio.to_thread(_call_api_sync, SEARCH_API_URL, current_params)
        
        if isinstance(api_data, dict) and "error" in api_data:
            print(f"âš ï¸ Lá»—i API á»Ÿ trang {pageNum}. Dá»«ng láº·p.")
            break 

        current_page_products = _parse_product_list(api_data)
        
        if not current_page_products:
            print(f"âœ… [SearchList] Trang {pageNum} tráº£ vá» rá»—ng. ÄÃ£ láº¥y háº¿t sáº£n pháº©m.")
            break 
            
        all_products.extend(current_page_products)
        pageNum += 1
        
    print(f"âœ… [SearchList] ÄÃ£ láº¥y tá»•ng cá»™ng {len(all_products)} sáº£n pháº©m.")

    # 3. PhÃ¢n tÃ­ch vÃ  TÃ³m táº¯t káº¿t quáº£ (Hiá»ƒn thá»‹ Ä‘áº§y Ä‘á»§)
    try:
        if not all_products:
            return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y sáº£n pháº©m nÃ o khá»›p vá»›i: '{searchText}'."

        total_found = len(all_products) 
        summary_lines = []
        for i, product in enumerate(all_products):
            name = product.get('item_name', product.get('name', 'N/A'))
            code = product.get('itemcode', product.get('item_code', product.get('code', 'N/A')))
            price = product.get('price', 0)
            
            summary_lines.append(f"â€¢ **{name}** (MÃ£: `{code}`) - GiÃ¡: {price:,.0f} VND")

        result_str = f"âœ… TÃ¬m tháº¥y {total_found} sáº£n pháº©m khá»›p vá»›i '{searchText}':\n"
        result_str += "\n".join(summary_lines)
        
        return result_str

    except Exception as e_parse:
        return f"âš ï¸ Lá»—i khi phÃ¢n tÃ­ch káº¿t quáº£: {e_parse}\n\nDá»¯ liá»‡u thÃ´: {str(api_data)[:300]}"

# (DÃ¡n 2 hÃ m nÃ y vÃ o khoáº£ng dÃ²ng 3770)

def _call_api_sync(url: str, api_params: dict):
    """(Má»šI - GLOBAL) Worker gá»i API (dÃ¹ng PUSH_SESSION)"""
    try:
        resp = PUSH_SESSION.get(
            url, headers={"Authorization": f"token {PUSH_API_TOKEN}"}, 
            params=api_params, 
            timeout=(3.05, PUSH_TIMEOUT), verify=PUSH_VERIFY_TLS,
        )
        if 200 <= resp.status_code < 300:
            return resp.json()
        else:
            return {"error": f"API Error {resp.status_code}", "details": resp.text[:300]}
    except Exception as e:
        return {"error": "Lá»—i káº¿t ná»‘i Python", "details": str(e)}

def _parse_product_list(api_data: Union[dict, list]) -> list:
    """(Má»šI - GLOBAL) Worker phÃ¢n tÃ­ch cáº¥u trÃºc JSON cá»§a API tÃ¬m kiáº¿m"""
    try:
        if isinstance(api_data, dict) and "data" in api_data and \
           isinstance(api_data["data"], dict) and "listproduct" in api_data["data"]:
            return api_data["data"]["listproduct"] # Cáº¥u trÃºc { data: { listproduct: [...] } }
        elif isinstance(api_data, dict) and "message" in api_data:
            return api_data["message"] # Cáº¥u trÃºc { message: [...] }
        elif isinstance(api_data, dict) and "data" in api_data and isinstance(api_data["data"], list):
            return api_data["data"] # Cáº¥u trÃºc { data: [...] }
        elif isinstance(api_data, list):
            return api_data # Cáº¥u trÃºc [...]
        return [] # KhÃ´ng tÃ¬m tháº¥y
    except Exception:
        return [] # Lá»—i phÃ¢n tÃ­ch

def _format_clean_data_as_markdown(
    clean_data_list: List[dict], 
) -> List[str]: # <-- Sá»¬A: Tráº£ vá» List[str]
    """
    (Cáº¬P NHáº¬T) Chuyá»ƒn Ä‘á»•i data sáº¡ch thÃ nh má»™t DANH SÃCH
    cÃ¡c chuá»—i Markdown (má»—i sáº£n pháº©m 1 chuá»—i) Ä‘á»ƒ dÃ¹ng cho Carousel.
    """
    
    # (HÃ m _html_to_markdown_parser khÃ´ng Ä‘á»•i)
    
    final_markdown_strings = [] # <-- Má»šI: Danh sÃ¡ch káº¿t quáº£
    
    if not clean_data_list:
        return [] # Tráº£ vá» danh sÃ¡ch rá»—ng

    for i, item in enumerate(clean_data_list):
        
        output_lines = [] # <-- Má»šI: Reset cho má»—i sáº£n pháº©m
        
        item_name = item.get("item_name", "N/A")
        item_code = item.get("item_code", "N/A")
        
        # TiÃªu Ä‘á» cho card
        output_lines.append(f"### {i+1}. {item_name} (MÃ£: `{item_code}`)")
        output_lines.append("---") # PhÃ¢n cÃ¡ch
        
        # 1. MÃ´ táº£
        description_html = item.get("description")
        description_md = _html_to_markdown_parser(description_html)
        if description_md:
            output_lines.append("")
            output_lines.append("**MÃ´ táº£:**")
            output_lines.append(description_md)

        # 2. Æ¯u Ä‘iá»ƒm
        advantages_html = item.get("advantages")
        advantages_md = _html_to_markdown_parser(advantages_html)
        if advantages_md:
            output_lines.append("")
            output_lines.append("**Æ¯u Ä‘iá»ƒm ná»•i báº­t:**")
            output_lines.append(advantages_md)

        # 3. ThÃ´ng sá»‘ ká»¹ thuáº­t
        specifications_html = item.get("specifications")
        specifications_md = _html_to_markdown_parser(specifications_html)
        if specifications_md:
            output_lines.append("")
            output_lines.append("**ThÃ´ng sá»‘ ká»¹ thuáº­t:**")
            output_lines.append(specifications_md)
        
        # 4. Video
        video_url = item.get("video")
        if video_url and video_url.strip().startswith("http"):
             output_lines.append("")
             output_lines.append("**Video:**")
             output_lines.append(video_url.strip())
        
        # ThÃªm chuá»—i Markdown cá»§a sáº£n pháº©m nÃ y vÃ o danh sÃ¡ch tá»•ng
        final_markdown_strings.append("\n".join(output_lines))
        
    return final_markdown_strings
# (DÃ¡n Tool 2 nÃ y vÃ o)
# (XÃ³a tool 'get_product_detail' cÅ© vÃ  thay báº±ng tool nÃ y)
def _html_to_markdown_parser(html_str: str) -> str:
    """
    (Má»šI) DÃ¹ng BeautifulSoup Ä‘á»ƒ dá»‹ch HTML thÃ´ tá»« API
    sang Markdown sáº¡ch.
    """
    if not html_str or not html_str.strip():
        return ""
        
    try:
        soup = BeautifulSoup(html_str, 'html.parser')
        output_lines = []

        # 1. Æ¯u tiÃªn: Xá»­ lÃ½ Báº£ng (<table>)
        table = soup.find('table')
        if table:
            headers = []
            # Láº¥y headers (thÆ°á»ng trong <thead> nhÆ°ng API nÃ y dÃ¹ng <tbody>)
            th_list = table.find_all('th')
            if th_list:
                headers = [th.get_text(strip=True) for th in th_list]
            
            # Náº¿u khÃ´ng cÃ³ <th>, thá»­ láº¥y <td> cá»§a dÃ²ng Ä‘áº§u tiÃªn
            if not headers:
                 first_row_tds = table.find('tr').find_all('td')
                 if len(first_row_tds) == 2: # Giáº£ Ä‘á»‹nh lÃ  báº£ng 2 cá»™t
                     headers = [h.get_text(strip=True) for h in first_row_tds]
                     # Bá» qua dÃ²ng header khi láº·p rows
                     all_rows = table.find_all('tr')[1:]
                 else: # KhÃ´ng parse Ä‘Æ°á»£c header
                     all_rows = table.find_all('tr')
            else:
                all_rows = table.find_all('tr')[1:] # Bá» qua dÃ²ng header th

            if headers:
                output_lines.append("| " + " | ".join(headers) + " |")
                output_lines.append("| " + " | ".join(['---'] * len(headers)) + " |")

            # Láº¥y cÃ¡c dÃ²ng ná»™i dung
            for row in all_rows:
                cells = [td.get_text(strip=True) for td in row.find_all('td')]
                if cells:
                    output_lines.append("| " + " | ".join(cells) + " |")
            
            return "\n".join(output_lines)

        # 2. Xá»­ lÃ½ Danh sÃ¡ch (<ul> <li>)
        ul_list = soup.find_all('ul')
        if ul_list:
            for li in soup.find_all('li'):
                # Giá»¯ nguyÃªn emoji/icon náº¿u cÃ³ vÃ  lÃ m sáº¡ch text
                text = li.get_text(strip=True)
                # (Logic giá»¯ emoji - hÆ¡i phá»©c táº¡p, táº¡m thá»i dÃ¹ng text)
                
                # Sá»­a lá»—i: Láº¥y luÃ´n cáº£ <strong>
                clean_text = ' '.join(li.stripped_strings)
                output_lines.append(f"- {clean_text}")
            return "\n".join(output_lines)
            
        # 3. Xá»­ lÃ½ Äoáº¡n vÄƒn (<p>)
        p_list = soup.find_all('p')
        if p_list:
            for p in p_list:
                text = p.get_text(strip=True)
                if text:
                    output_lines.append(f"- {text}")
            return "\n".join(output_lines)

        # 4. Fallback: Náº¿u khÃ´ng pháº£i 3 dáº¡ng trÃªn, chá»‰ láº¥y text
        return soup.get_text(strip=True, separator="\n")

    except Exception as e:
        print(f"âš ï¸ Lá»—i _html_to_markdown_parser: {e}. Tráº£ vá» text thÃ´.")
        # Tráº£ vá» text thÃ´ (Ä‘Ã£ strip) náº¿u parse lá»—i
        try:
            return BeautifulSoup(html_str, 'html.parser').get_text(strip=True)
        except:
            return "" # Tráº£ vá» rá»—ng náº¿u lá»—i náº·ng
# (THAY THáº¾ CLASS NÃ€Y - khoáº£ng dÃ²ng 3945)
class DetailSearchSchema(BaseModel):
    query: str = Field(..., description="ToÃ n bá»™ cÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng vá» má»™t Sáº¢N PHáº¨M (product) cá»¥ thá»ƒ. "
                                       "VÃ­ dá»¥: 'thÃ´ng sá»‘ mÃ¡y cáº¯t cá» w451', 'Æ°u Ä‘iá»ƒm cá»§a H007-0104'. "
                                       "KHÃ”NG dÃ¹ng cho ghi chÃº server (vÃ­ dá»¥: 'CH-SQLDB...').")
    
# (TÃ¬m hÃ m nÃ y trong app.py, khoáº£ng dÃ²ng 3950, vÃ  THAY THáº¾ TOÃ€N Bá»˜)
@tool("get_product_detail", args_schema=DetailSearchSchema)
async def get_product_detail(query: str) -> str:
    """
    (TOOL 2 - Tá»I Æ¯U HÃ“A 5.0 - CAROUSEL)
    Tráº£ vá» má»™t chuá»—i JSON Ä‘áº·c biá»‡t Ä‘á»ƒ on_message
    cÃ³ thá»ƒ render dÆ°á»›i dáº¡ng Carousel (scroll ngang).
    (Sá»¬A Lá»–I 6.0: Láº¥y 'avatarproduct' vÃ  ghÃ©p URL)
    """
    print(f"ðŸ“ž [SmartDetail] (Tool 2) Báº¯t Ä‘áº§u. Query gá»‘c: '{query}'")
    
    # 1. Láº¥y cÃ¡c biáº¿n session (Giá»¯ nguyÃªn)
    llm = cl.user_session.get("llm_logic") 
    user_id_str = cl.user_session.get("user_id_str")
    if not all([llm, user_id_str, SEARCH_API_URL, DETAIL_API_URL]):
        return "âŒ Lá»—i: Cáº¥u hÃ¬nh há»‡ thá»‘ng bá»‹ thiáº¿u (LLM, UserID hoáº·c API URL)."

    # --- BÆ¯á»šC 1: TÃCH Tá»ª KHÃ“A (Giá»¯ nguyÃªn) ---
    searchText = ""
    try:
        print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 1a: DÃ¹ng LLM trÃ­ch xuáº¥t searchText tá»« query...")
        prompt_extract = f"""
        CÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng: "{query}"
        Nhiá»‡m vá»¥: TrÃ­ch xuáº¥t TÃŠN Sáº¢N PHáº¨M (hoáº·c MÃƒ Sáº¢N PHáº¨M) tá»« cÃ¢u há»i trÃªn Ä‘á»ƒ dÃ¹ng cho tÃ¬m kiáº¿m API.
        QUY Táº®C:
        - Chá»‰ tráº£ vá» TÃŠN/MÃƒ sáº£n pháº©m (vÃ­ dá»¥: 'mÃ¡y cáº¯t cá» oshima 541', 'H007-0077').
        - Bá» qua cÃ¡c tá»« chá»‰ hÃ nh Ä‘á»™ng (nhÆ° 'mÃ´ táº£', 'thÃ´ng sá»‘', 'cho tÃ´i', 'xem').
        - KHÃ”NG giáº£i thÃ­ch.
        TÃªn/MÃ£ sáº£n pháº©m:
        """
        resp_extract = await llm.ainvoke(prompt_extract)
        searchText = resp_extract.content.strip().strip("`'\"")
        if not searchText:
            return f"âŒ Lá»—i (BÆ°á»›c 1a): LLM khÃ´ng thá»ƒ trÃ­ch xuáº¥t tÃªn sáº£n pháº©m tá»« '{query}'."
        print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 1b: LLM Ä‘Ã£ trÃ­ch xuáº¥t searchText = '{searchText}'")
    except Exception as e_step1:
        return f"âŒ Lá»—i nghiÃªm trá»ng (BÆ°á»›c 1a - LLM Extract): {e_step1}"

    # --- BÆ¯á»šC 2: TÃŒM Sáº¢N PHáº¨M (Giá»¯ nguyÃªn) ---
    search_params = {
        "searchText": searchText, "user": user_id_str, "filterdata": "{}", "customer": "", "guest": "0", 
        "cartname": "", "minprice": 0, "maxprice": 9999999999, "sortBy": "", 
        "listCheckedCategory": "", "listCheckedBrands": "", "listCheckItemGroupCrm": "", 
        "listCheckDocQuyen": "", "warehouse": "", "typeOrder": "",
        "pageNum": "1" , "warehouse":"Kho HÃ  Ná»™i - O"
    }
    print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 2: Gá»i Search API vá»›i search_params='{search_params}'")
    api_data = await asyncio.to_thread(_call_api_sync, SEARCH_API_URL, search_params)
    print(f"ðŸ“ž [SmartDetail] data api'{api_data}'")
    if isinstance(api_data, dict) and "error" in api_data:
        return f"âŒ Lá»—i khi tÃ¬m kiáº¿m (BÆ°á»›c 2): {api_data.get('details')}"
    all_products = _parse_product_list(api_data)
    if not all_products:
        return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y sáº£n pháº©m nÃ o khá»›p vá»›i: '{searchText}'."
    
    # --- BÆ¯á»šC 3: Láº¤Y CHI TIáº¾T (ÄÃƒ Sá»¬A Lá»–I IMAGE) ---
    print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 3: TÃ¬m tháº¥y {len(all_products)} sáº£n pháº©m. Äang gá»i {len(all_products)} API chi tiáº¿t CÃ™NG LÃšC...")
    all_clean_data = [] 
    try:
        api_tasks = []
        products_to_process = [] 
        for product in all_products:
            item_code = product.get('itemcode')
            if not item_code: continue
            detail_params = {"prodcutname": item_code, "user": user_id_str}
            api_tasks.append(asyncio.to_thread(_call_api_sync, DETAIL_API_URL, detail_params))
            products_to_process.append(product)
        if not api_tasks:
            return "âŒ Lá»—i: ÄÃ£ tÃ¬m tháº¥y sáº£n pháº©m nhÆ°ng khÃ´ng cÃ³ 'itemcode' nÃ o há»£p lá»‡."
            
        results = await asyncio.gather(*api_tasks)
        
        print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 3.5: ÄÃ£ láº¥y {len(results)} chi tiáº¿t. Äang trÃ­ch xuáº¥t...")
        
        # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (Gá»˜P Tá»ª Láº¦N TRÆ¯á»šC) ðŸš€ ---
        for product, detail_data_item in zip(products_to_process, results):
            if not (isinstance(detail_data_item, dict) and "error" in detail_data_item):
                
                # --- ðŸš€ LOGIC GHÃ‰P URL (ÄÃƒ Sá»¬A THEO YÃŠU Cáº¦U Cá»¦A Báº N) ðŸš€ ---
                relative_path = product.get('avatarproduct') # 1. Láº¥y 'avatarproduct'
                full_image_url = None # 2. Máº·c Ä‘á»‹nh lÃ  None
                
                if relative_path:
                    # 3. Chá»‰ ghÃ©p náº¿u nÃ³ lÃ  Ä‘Æ°á»ng dáº«n (khÃ´ng pháº£i http)
                    if not relative_path.startswith('http'):
                        # 4. Xá»­ lÃ½ lá»—i double slash (//files/ hoáº·c /files/)
                        if relative_path.startswith('//'):
                            relative_path = relative_path[1:] # //files/ -> /files/
                        elif not relative_path.startswith('/'):
                            relative_path = '/' + relative_path # files/ -> /files/
                        
                        # 5. GhÃ©p URL
                        full_image_url = f"https://ocrm.oshima.vn{relative_path}"
                
                # --- ðŸš€ Káº¾T THÃšC LOGIC GHÃ‰P URL ðŸš€ ---

                clean_item = {
                    # --- Dá»¯ liá»‡u tá»« Search (product) ---
                    "item_name": product.get('item_name', 'N/A'),
                    "item_code": product.get('itemcode', 'N/A'),
                    "image": full_image_url, # <-- ðŸš€ Sá»¬A: DÃ¹ng URL Ä‘Ã£ ghÃ©p
                    "url": product.get('url'),     # <-- Giá»¯ nguyÃªn (tá»« láº§n trÆ°á»›c)
                    "category": product.get('category'), # <-- Giá»¯ nguyÃªn (tá»« láº§n trÆ°á»›c)
                    
                    # --- Dá»¯ liá»‡u tá»« Detail (detail_data_item) ---
                    "description": _get_detail_field(detail_data_item, "description22"),
                    "advantages": _get_detail_field(detail_data_item, "product_advantages"),
                    "specifications": _get_detail_field(detail_data_item, "product_specifications"),
                    "video": _get_detail_field(detail_data_item, "testvideo")
                }
                all_clean_data.append(clean_item)
        # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
        
    except Exception as e_step3:
        return f"âŒ Lá»—i nghiÃªm trá»ng (BÆ°á»›c 3 - Parallel Detail): {e_step3}"
    
    if not all_clean_data:
        return f"âŒ Lá»—i: ÄÃ£ tÃ¬m tháº¥y {len(all_products)} sáº£n pháº©m nhÆ°ng khÃ´ng thá»ƒ láº¥y chi tiáº¿t."

    # --- BÆ¯á»šC 4 (Sá»¬A Láº I Tá»ª Láº¦N TRÆ¯á»šC): ÄÃ“NG GÃ“I Dá»® LIá»†U Sáº CH (RAW) ---
    print(f"ðŸ“ž [SmartDetail] BÆ°á»›c 4 (Carousel): ÄÃ³ng gÃ³i {len(all_clean_data)} sáº£n pháº©m (dá»¯ liá»‡u thÃ´) thÃ nh JSON...")
    try:
        # 1. Táº¡o payload
        json_payload = {
            "search_text_vn": searchText, 
            "products": all_clean_data  # <-- ðŸš€ TRUYá»€N Dá»® LIá»†U Sáº CH (LIST[DICT])
        }
        
        # 2. ÄÃ³ng gÃ³i vÃ  tráº£ vá» "chuá»—i ma thuáº­t"
        json_string = json.dumps(json_payload, ensure_ascii=False)
        return f"<CAROUSEL_PRODUCTS>{json_string}</CAROUSEL_PRODUCTS>"
        
    except Exception as e_step4:
        return f"âŒ Lá»—i khi format (BÆ°á»›c 4 Carousel): {e_step4}"
# =========================================================

# --- Má»šI: Äá»‹nh nghÄ©a Schema cho Tool á»Ÿ pháº¡m vi toÃ n cá»¥c ---
class DatLichSchema(BaseModel):
    noi_dung_nhac: str = Field(..., description="Ná»™i dung nháº¯c, vÃ­ dá»¥: 'Äi táº¯m'")
    thoi_gian: str = Field(..., description="Thá»i gian tá»± nhiÃªn: '1 phÃºt ná»¯a', '20:15', 'mai 8h'")
    escalate: bool = Field(False, description="Náº¿u True: nháº¯c 1 láº§n Ä‘Ãºng giá», rá»“i láº·p 5s náº¿u chÆ°a pháº£n há»“i")

class LuuThongTinSchema(BaseModel):
    noi_dung: str = Field(..., description="Ná»™i dung thÃ´ng tin (vÄƒn báº£n) cáº§n lÆ°u trá»¯. KHÃ”NG dÃ¹ng cho URL hoáº·c website.")
    
    
class DoiMatKhauSchema(BaseModel):
    email: str = Field(..., description="Email cá»§a user cáº§n Ä‘á»•i máº­t kháº©u")
    new_password: str = Field(..., description="Máº­t kháº©u má»›i (dáº¡ng text thÃ´) cho user Ä‘Ã³")
# (DÃN CLASS Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 3500)
class TimCongViecSchema(BaseModel):
    thoi_gian: str = Field(..., description="MÃ´ táº£ thá»i gian (vÃ­ dá»¥: 'hÃ´m nay', 'ngÃ y mai', 'tuáº§n nÃ y', 'thÃ¡ng 11')")
    
class PushThuSchema(BaseModel):
    noidung: str = Field(description="Ná»™i dung thÃ´ng bÃ¡o Ä‘á»ƒ push ngay")
# (THAY THáº¾ CLASS NÃ€Y - khoáº£ng dÃ²ng 3690)
class LayThongTinUserSchema(BaseModel):
    email: str = Field(..., description="Äá»‹a chá»‰ email Cá»¤ THá»‚ (vÃ­ dá»¥: 'user@example.com') cá»§a user Há»† THá»NG (trong CSDL) cáº§n tra cá»©u.")
class HienThiWebSchema(BaseModel):
    url: str = Field(..., description="URL Ä‘áº§y Ä‘á»§ (vÃ­ dá»¥: https://...) cá»§a trang web hoáº·c video cáº§n nhÃºng.")
# -----------------------------------------------------------
def save_pending_action(tool_name: str, args: dict):
    """LÆ°u lá»‡nh Ä‘ang chá» (deletion) vÃ o session Ä‘á»ƒ Ä‘á»£i xÃ¡c nháº­n."""
    try:
        data = {
            "tool_name": tool_name,
            "args": args,
            "timestamp": datetime.now().isoformat()
        }
        cl.user_session.set("pending_deletion", data)
        
        # --- DEBUG ---
        data_check = cl.user_session.get("pending_deletion")
        print(f"âœ… [Debug] save_pending_action: ÄÃ£ LÆ¯U vÃ o session: {data_check}")
        # --- Káº¾T THÃšC DEBUG ---
        
    except Exception as e:
        print(f"âŒ [Debug] LError khi save_pending_action: {e}")
# (TÃ¬m hÃ m _clean_context_for_llm (khoáº£ng dÃ²ng 3080) vÃ  THAY THáº¾)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3030)
def _build_clean_context_for_llm(
    docs_goc_content: list, 
    ids_goc: list # <-- (Sá»¬A Lá»–I 65) ThÃªm ids_goc
) -> str:
    """Helper: (Sá»¬A Lá»–I 65) Táº¡o context Sáº CH
    DÃ¹ng DOC_ID (UUID) lÃ m TAG Ä‘á»ƒ so khá»›p tuyá»‡t Ä‘á»‘i.
    """
    clean_parts = []
    
    # (Sá»¬A) Láº·p qua cáº£ 3 list
    for i, (content, doc_id) in enumerate(zip(docs_goc_content, ids_goc)):
        
        # --- ðŸš€ Báº®T Äáº¦U Sá»¬A LOGIC ðŸš€ ---
        
        # 1. Bá» qua cÃ¡c chuá»—i metadata cÅ©
        if "| fact_key=" in content or content.startswith(("FACT:", "[REMINDER_")):
             continue
             
        # 2. Xá»­ lÃ½ [IMAGE]/[FILE] (náº¿u cÃ³)
        type_tag = "[TEXT]" 
        note_str = ""
        
        if content.startswith(("[IMAGE]", "[FILE]")):
            type_tag = "[IMAGE]" if "[IMAGE]" in content else "[FILE]"
            note_match = re.search(r"note=([^|]+)", content)
            note_str = note_match.group(1).strip() if note_match else "(khÃ´ng ghi chÃº)"
        
        else: # ÄÃ¢y lÃ  [TEXT]
            note_str = content.strip() # DÃ¹ng chÃ­nh ná»™i dung
            
        # 3. XÃ¢y dá»±ng chuá»—i "sáº¡ch"
        # (Sá»¬A) DÃ¹ng DOC_ID (vÃ­ dá»¥: <b48f1f15...>) lÃ m TAG
        clean_parts.append(f"<{doc_id}>{type_tag} | note={note_str}</{doc_id}>")
        
        # --- ðŸš€ Káº¾T THÃšC Sá»¬A LOGIC ðŸš€ ---
        
    return "\n".join(clean_parts)

# (TÃ¬m hÃ m _is_general_query, khoáº£ng dÃ²ng 3080, vÃ  THAY THáº¾ TOÃ€N Bá»˜)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3080)
async def _is_general_query(llm: ChatOpenAI, query: str, fact_key: str) -> bool:
    """
    (Sá»¬A Lá»–I 64: Tá»I Æ¯U HÃ“A V3 - NGHIÃŠM NGáº¶T)
    Náº¿u phÃ¡t hiá»‡n "tá»« chi tiáº¿t" (extra_words_str) -> Buá»™c SPECIFIC.
    """
    try:
        # 1. Chuáº©n hÃ³a
        query_clean = unidecode.unidecode(query.lower().strip())
        key_clean = fact_key.replace("_", " ").lower().strip()
        
        # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I LOGIC Tá»I Æ¯U (V3) ðŸš€ ---
        
        # 2. (Tá»‘i Æ°u) Kiá»ƒm tra
        if key_clean in query_clean:
            extra_words_str = query_clean.replace(key_clean, "").strip()
            
            # XÃ³a cÃ¡c "stop word"
            extra_words_str = extra_words_str.replace("xem", "").replace("tim", "").strip()
            extra_words_str = extra_words_str.replace("hinh", "").replace("anh", "").strip()
            extra_words_str = extra_words_str.replace("file", "").replace("ds", "").strip() # (Bá»• sung)
            
            if not extra_words_str:
                # Náº¿u khÃ´ng cÃ²n tá»« nÃ o -> ÄÃ¢y lÃ  GENERAL
                print(f"[_is_general_query] Tá»‘i Æ°u V3: Query khá»›p chÃ­nh xÃ¡c. ÄÃ¡nh dáº¥u GENERAL.")
                return True
            else:
                # Náº¿u cÃ²n tá»« (vÃ­ dá»¥: "nhan su") -> ÄÃ¢y lÃ  SPECIFIC
                print(f"[_is_general_query] Tá»‘i Æ°u V3: Query cÃ³ tá»« chi tiáº¿t ('{extra_words_str}').")
                print(f"[_is_general_query] -> BUá»˜C Lá»ŒC (SPECIFIC). (Bá» qua LLM B3)")
                return False # <-- (Sá»¬A Lá»–I 64 Náº°M á»ž ÄÃ‚Y)
        
        # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I LOGIC Tá»I Æ¯U ðŸš€ ---

        # 3. Náº¿u tá»‘i Æ°u tháº¥t báº¡i -> Há»i LLM (an toÃ n)
        # (VÃ­ dá»¥: query 'tÃ´i thÃ­ch Äƒn gÃ¬?' -> key 'so_thich' (key khÃ´ng cÃ³ trong query))
        prompt = f"""Báº¡n lÃ  má»™t chuyÃªn gia phÃ¢n loáº¡i Ã½ Ä‘á»‹nh.
        
        CÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng (Query): "{query}"
        Danh má»¥c (Category): "{fact_key}" (NghÄ©a lÃ : "{key_clean}")

        Nhiá»‡m vá»¥: CÃ¢u há»i nÃ y lÃ  yÃªu cáº§u CHUNG (láº¥y táº¥t cáº£) 
        hay yÃªu cáº§u Cá»¤ THá»‚ (lá»c 1 cÃ¡i)?

        VÃ­ dá»¥ 1:
        Query: "xem anh gia dinh"
        Category: "anh_gia_dinh"
        -> Ã Ä‘á»‹nh: CHUNG (láº¥y táº¥t cáº£ 'anh_gia_dinh')
        Output: GENERAL

        VÃ­ dá»¥ 2:
        Query: "anh noi quy gia dinh"
        Category: "anh_gia_dinh"
        -> Ã Ä‘á»‹nh: Cá»¤ THá»‚ (lá»c 'noi quy' tá»« 'anh_gia_dinh')
        Output: SPECIFIC
        
        VÃ­ dá»¥ 3 (QUAN TRá»ŒNG):
        Query: "anh du lich ha long"
        Category: "anh_du_lich"
        -> Ã Ä‘á»‹nh: Cá»¤ THá»‚ (lá»c 'ha long' tá»« 'anh_du_lich')
        Output: SPECIFIC

        Tráº£ lá»i CHÃNH XÃC má»™t tá»«: 'GENERAL' (chung) hoáº·c 'SPECIFIC' (cá»¥ thá»ƒ).
        """
        
        resp = await llm.ainvoke(prompt)
        result = resp.content.strip().upper()
        
        print(f"[_is_general_query] LLM (BÆ°á»›c 3) phÃ¢n loáº¡i: '{result}'")
        return (result == "GENERAL")
        
    except Exception as e:
        print(f"âŒ Lá»—i _is_general_query: {e}. Máº·c Ä‘á»‹nh lÃ  SPECIFIC.")
        return False # An toÃ n: máº·c Ä‘á»‹nh lÃ  lá»c (SPECIFIC)
    
    
# (DÃ¡n hÃ m Má»šI HOÃ€N TOÃ€N nÃ y vÃ o, ngay trÆ°á»›c hÃ m hoi_thong_tin)
async def _display_rag_result(content_goc: str) -> bool:
    """
    (Má»šI) Helper: PhÃ¢n tÃ­ch má»™t chuá»—i 'content' tá»« RAG
    vÃ  hiá»ƒn thá»‹ nÃ³ (áº¢nh, File, Video, Link, Text) ra UI.
    Tráº£ vá» True náº¿u hiá»ƒn thá»‹ thÃ nh cÃ´ng.
    """
    
    # --- 1. Xá»­ lÃ½ [IMAGE] / [FILE] (cÃ³ cáº¥u trÃºc) ---
    if content_goc.startswith(("[IMAGE]", "[FILE]")):
        try:
            goc_name_match = re.search(r"name=([^|]+)", content_goc)
            goc_note_match = re.search(r"note=([^|]+)", content_goc)
            path_match = re.search(r"path=([^|]+)", content_goc)

            if not path_match: return False # Báº¯t buá»™c pháº£i cÃ³ path
            
            goc_name = goc_name_match.group(1).strip() if goc_name_match else "N/A"
            goc_note = goc_note_match.group(1).strip() if goc_note_match else "(khÃ´ng ghi chÃº)"
            full_path = path_match.group(1).strip()
            saved_name = os.path.basename(full_path)
            safe_href = f"/public/files/{saved_name}"
            safe_name = html.escape(goc_name)

            if "[IMAGE]" in content_goc:
                await cl.Message(
                    content=f"**áº¢nh Ä‘Ã£ lÆ°u:** {safe_name}\n*Ghi chÃº: {goc_note}*\n![{safe_name}]({safe_href})"
                ).send()
                return True
            else: # [FILE]
                await cl.Message(
                    content=f"**File Ä‘Ã£ lÆ°u:** [{safe_name}]({safe_href})\n*Ghi chÃº: {goc_note}*"
                ).send()
                return True
        except Exception as e:
            print(f"âŒ Lá»—i hiá»ƒn thá»‹ [IMAGE]/[FILE]: {e}")
            return False

    # --- 2. Xá»­ lÃ½ [WEB_LINK] / Link... (dáº¡ng text) ---
    if content_goc.startswith(("[WEB_LINK]", "Link video YouTube", "Link trang web")):
        try:
            # (TÃ¬m URL, ká»ƒ cáº£ khi nÃ³ náº±m trong |note=...|)
            url_match = re.search(r"(https?://[^\s|]+)", content_goc)
            if not url_match: return False
            
            url = url_match.group(1).strip()
            is_youtube = ("youtube.com" in url) or ("youtu.be" in url)
            
            if is_youtube:
                watch_url = _convert_to_watch_url(url)
                video_element = ClVideo(url=watch_url, name="Video", display="inline")
                await cl.Message(
                    content=f"**Video Ä‘Ã£ lÆ°u:** {watch_url}",
                    elements=[video_element],
                ).send()
                return True
            else: # Web link
                await cl.Message(
                    content=f"**Trang web Ä‘Ã£ lÆ°u:** [{url}]({url})"
                ).send()
                return True
        except Exception as e:
            print(f"âŒ Lá»—i hiá»ƒn thá»‹ [WEB_LINK]: {e}")
            return False

    # --- 3. Bá» qua cÃ¡c chuá»—i há»‡ thá»‘ng ---
    if content_goc.startswith(("[REMINDER_", "FACT:", "[FILE_UNSUPPORTED]", "[ERROR_PROCESSING_FILE]", "TrÃ­ch tá»« tÃ i liá»‡u:")):
        return False

    # --- 4. Hiá»ƒn thá»‹ Ghi chÃº (VÄƒn báº£n thuáº§n tÃºy) ---
    try:
        # Äáº£m báº£o nÃ³ khÃ´ng pháº£i lÃ  chuá»—i rá»—ng
        if content_goc and content_goc.strip():
            await cl.Message(
                content=f"**Ghi chÃº Ä‘Ã£ lÆ°u:**\n```\n{content_goc}\n```"
            ).send()
            return True
        else:
            return False
    except Exception as e:
        print(f"âŒ Lá»—i hiá»ƒn thá»‹ Ghi chÃº: {e}")
        return False
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3280)
async def _display_rag_result(content_goc: str) -> bool:
    """
    (Má»šI) Helper: PhÃ¢n tÃ­ch má»™t chuá»—i 'content' tá»« RAG
    vÃ  hiá»ƒn thá»‹ nÃ³ (áº¢nh, File, Video, Link, Text) ra UI.
    Tráº£ vá» True náº¿u hiá»ƒn thá»‹ thÃ nh cÃ´ng.
    (Sá»¬A Lá»–I 28: ThÃªm bá»™ lá»c cho 'fact_key=' vÃ  cÃ¡c metadata khÃ¡c)
    (Sá»¬A Lá»–I 29: Bá» block code ``` khi hiá»ƒn thá»‹ text)
    """
    
    # --- 0. (Má»šI) Bá» qua táº¥t cáº£ metadata ---
    if "| fact_key=" in content_goc:
        # Náº¿u chuá»—i nÃ y chá»©a tag | fact_key=
        # (ChÃºng ta giáº£ Ä‘á»‹nh Ä‘Ã¢y lÃ  metadata vÃ  khÃ´ng hiá»ƒn thá»‹)
        return False
        
    # --- 1. Xá»­ lÃ½ [IMAGE] / [FILE] ---
    if content_goc.startswith(("[IMAGE]", "[FILE]")):
        try:
            goc_name_match = re.search(r"name=([^|]+)", content_goc)
            goc_note_match = re.search(r"note=([^|]+)", content_goc)
            path_match = re.search(r"path=([^|]+)", content_goc)

            if not path_match: return False # Báº¯t buá»™c pháº£i cÃ³ path
            
            goc_name = goc_name_match.group(1).strip() if goc_name_match else "N/A"
            goc_note = goc_note_match.group(1).strip() if goc_note_match else "(khÃ´ng ghi chÃº)"
            full_path = path_match.group(1).strip()
            saved_name = os.path.basename(full_path)
            safe_href = f"/public/files/{saved_name}"
            safe_name = html.escape(goc_name)

            if "[IMAGE]" in content_goc:
                await cl.Message(
                    content=f"**áº¢nh Ä‘Ã£ lÆ°u:** {safe_name}\n*Ghi chÃº: {goc_note}*\n![{safe_name}]({safe_href})"
                ).send()
                return True
            else: # [FILE]
                await cl.Message(
                    content=f"**File Ä‘Ã£ lÆ°u:** [{safe_name}]({safe_href})\n*Ghi chÃº: {goc_note}*"
                ).send()
                return True
        except Exception as e:
            print(f"âŒ Lá»—i hiá»ƒn thá»‹ [IMAGE]/[FILE]: {e}")
            return False

    # --- 2. Xá»­ lÃ½ [WEB_LINK] / Link... ---
    if content_goc.startswith(("[WEB_LINK]", "Link video YouTube", "Link trang web")):
        try:
            url_match = re.search(r"(https?://[^\s|]+)", content_goc)
            if not url_match: return False
            
            url = url_match.group(1).strip()
            is_youtube = ("youtube.com" in url) or ("youtu.be" in url)
            
            if is_youtube:
                watch_url = _convert_to_watch_url(url)
                video_element = ClVideo(url=watch_url, name="Video", display="inline")
                await cl.Message(
                    content=f"**Video Ä‘Ã£ lÆ°u:** {watch_url}",
                    elements=[video_element],
                ).send()
                return True
            else: # Web link
                await cl.Message(
                    content=f"**Trang web Ä‘Ã£ lÆ°u:** [{url}]({url})"
                ).send()
                return True
        except Exception as e:
            print(f"âŒ Lá»—i hiá»ƒn thá»‹ [WEB_LINK]: {e}")
            return False

    # --- 3. Bá» qua cÃ¡c chuá»—i há»‡ thá»‘ng ---
    if content_goc.startswith(("[REMINDER_", "FACT:", "[FILE_UNSUPPORTED]", "[ERROR_PROCESSING_FILE]", "TrÃ­ch tá»« tÃ i liá»‡u:")):
        return False

    # --- 4. Hiá»ƒn thá»‹ Ghi chÃº (VÄƒn báº£n thuáº§n tÃºy) ---
    try:
        if content_goc and content_goc.strip():
            
            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I (THEO YÃŠU Cáº¦U Cá»¦A Báº N) ðŸš€ ---
            # (Bá» dáº¥u ```)
            await cl.Message(
                content=f"**Ghi chÃº Ä‘Ã£ lÆ°u:**\n\n{content_goc}"
            ).send()
            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---
            
            return True
        else:
            return False
    except Exception as e:
        print(f"âŒ Lá»—i hiá»ƒn thá»‹ Ghi chÃº: {e}")
        return False
# (DÃN HÃ€M Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 2990)
def _helper_sort_results_by_timestamp(
    ids: List[str], 
    docs: List[str], 
    metadatas: List[dict]
) -> List[tuple[str, str, dict]]:
    """
    (Má»šI - V94) Helper: Sáº¯p xáº¿p káº¿t quáº£ Chroma
    theo 'timestamp' (má»›i nháº¥t lÃªn Ä‘áº§u).
    """
    temp_results_list = []
    
    # 1. Gá»™p 3 list láº¡i
    for doc_id, content, metadata in zip(ids, docs, metadatas):
        ts_str = "1970-01-01T00:00:00+00:00" # Má»‘c Unix (cho data cÅ©)
        
        # (Sá»­a lá»—i V91 - Chá»‘ng None)
        if metadata and metadata.get("timestamp"):
            ts_str = metadata.get("timestamp")
        
        temp_results_list.append({
            "id": doc_id, 
            "content": content, 
            "metadata": metadata, 
            "timestamp_str": ts_str
        })
    
    # 2. Sáº¯p xáº¿p (má»›i nháº¥t -> cÅ© nháº¥t)
    try:
        sorted_temp_list = sorted(
            temp_results_list, 
            key=lambda x: x["timestamp_str"], 
            reverse=True
        )
    except Exception as e_sort:
        print(f"âš ï¸ Lá»—i khi sáº¯p xáº¿p timestamp (V94 Helper): {e_sort}. DÃ¹ng danh sÃ¡ch gá»‘c.")
        sorted_temp_list = temp_results_list

    # 3. Tráº£ vá» dáº¡ng list of tuples
    return [
        (item["id"], item["content"], item["metadata"]) 
        for item in sorted_temp_list
    ]
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3000)
def _build_rag_filter_from_query(query: str) -> Optional[dict]:
    """(Sá»¬A Lá»–I V89 + FILE TYPE DETECTION + V103: Táº¤T Cáº¢ FILE/áº¢NH)
    Thay vÃ¬ .startswith (quÃ¡ kháº¯t khe), dÃ¹ng regex
    Ä‘á»ƒ tÃ¬m Tá»ª KHÃ“A (word) 'anh'/'hinh'/'file'.
    
    THÃŠM: PhÃ¡t hiá»‡n loáº¡i file cá»¥ thá»ƒ (word, excel, pdf)
    vÃ  lá»c theo file_type trong metadata.
    
    THÃŠM V103: PhÃ¡t hiá»‡n "táº¥t cáº£", "ds", hoáº·c "file + áº£nh" â†’ láº¥y Cáº¢ FILE VÃ€ IMAGE
    """
    
    q_low = unidecode.unidecode(query.lower())
    
    # --- ðŸš€ V103/V108: PHÃT HIá»†N YÃŠU Cáº¦U Láº¤Y Táº¤T Cáº¢ ðŸš€ ---
    # Case 1: CÃ³ tá»« "táº¥t cáº£", "ds", "danh sÃ¡ch" (KHÃ”NG BAO Gá»’M "trong" - vÃ¬ "trong danh má»¥c" lÃ  lá»c fact_key)
    is_all_request = bool(re.search(r'\b(tat ca|táº¥t cáº£|all|ds|danh sach)\b', q_low))
    has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low))
    
    # Case 2: CÃ³ Cáº¢ "file" VÃ€ "áº£nh" trong cÃ¹ng query â†’ muá»‘n láº¥y cáº£ hai
    has_both_file_and_image = (
        bool(re.search(r'\b(file|tai lieu|tÃ i liá»‡u)\b', q_low)) and 
        bool(re.search(r'\b(anh|hinh|image)\b', q_low))
    )
    
    # V108: Náº¿u cÃ³ "ds/xem/táº¥t cáº£" + "trong" â†’ KHÃ”NG filter entry_type (láº¥y cáº£ text + file)
    if is_all_request and has_in_category:
        print(f"[_build_rag_filter] (V108) PhÃ¡t hiá»‡n 'ds/xem TRONG danh má»¥c' â†’ KHÃ”NG lá»c entry_type (láº¥y cáº£ text + file).")
        return None  # KhÃ´ng filter entry_type, Ä‘á»ƒ láº¥y táº¥t cáº£
    
    # V103: Náº¿u chá»‰ cÃ³ "ds/táº¥t cáº£" (KHÃ”NG cÃ³ "trong") â†’ Láº¥y file_master
    if is_all_request or has_both_file_and_image:
        print(f"[_build_rag_filter] (V103) PhÃ¡t hiá»‡n yÃªu cáº§u Táº¤T Cáº¢ FILE/áº¢NH â†’ Lá»c entry_type=file_master.")
        return {"entry_type": "file_master"}
    # --- ðŸš€ Káº¾T THÃšC V103/V108 ðŸš€ ---
    
    # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V89 (Regex) ðŸš€ ---
    
    # 0. (Má»šI) Kiá»ƒm tra loáº¡i file Cá»¤ THá»‚ TRÆ¯á»šC (Ä‘á»ƒ trÃ¡nh nháº§m vá»›i tÃªn file)
    # Pattern: "xem ds file word", "file excel", "tai lieu pdf", v.v.
    # Quan trá»ng: Kiá»ƒm tra ngá»¯ cáº£nh "ds", "danh sach", "xem", "tat ca" Ä‘á»ƒ trÃ¡nh nháº§m vá»›i tÃªn file
    has_list_context = bool(re.search(r'\b(ds|danh sach|xem|tat ca|táº¥t cáº£|list|liet ke|liá»‡t kÃª)\b', q_low))
    
    if has_list_context:
        # Kiá»ƒm tra tá»«ng loáº¡i file cá»¥ thá»ƒ
        if re.search(r'\b(word|docx?|van ban|vÄƒn báº£n)\b', q_low):
            print(f"[_build_rag_filter] PhÃ¡t hiá»‡n lá»c file WORD.")
            return {
                "$and": [
                    {"file_type": "word"},
                    {"entry_type": "file_master"}
                ]
            }
        
        if re.search(r'\b(excel|xlsx?|xls|trang tinh|trang tÃ­nh)\b', q_low):
            print(f"[_build_rag_filter] PhÃ¡t hiá»‡n lá»c file EXCEL.")
            return {
                "$and": [
                    {"file_type": "excel"},
                    {"entry_type": "file_master"}
                ]
            }
        
        if re.search(r'\bpdf\b', q_low):
            print(f"[_build_rag_filter] PhÃ¡t hiá»‡n lá»c file PDF.")
            return {
                "$and": [
                    {"file_type": "pdf"},
                    {"entry_type": "file_master"}
                ]
            }
    
    # 1. (Sá»¬A) Æ¯u tiÃªn: TÃ¬m (chá»‰) áº£nh
    # (TÃ¬m tá»« 'anh' hoáº·c 'hinh' Ä‘á»©ng riÃªng láº»)
    if re.search(r"\b(anh|hinh|images?|imgs?)\b", q_low):
         print(f"[_build_rag_filter] (Sá»­a lá»—i V89) PhÃ¡t hiá»‡n lá»c (chá»‰) áº£nh Gá»C (Regex).")
         return {
             "$and": [
                 {"file_type": "image"},
                 {"entry_type": "file_master"}
             ]
         }

    # 2. (Sá»¬A) TÃ¬m file Gá»C (CHUNG CHUNG - táº¥t cáº£ loáº¡i file)
    # Chá»‰ khi KHÃ”NG cÃ³ loáº¡i file cá»¥ thá»ƒ á»Ÿ trÃªn
    file_keywords = ["file", "tai lieu", "tÃ i liá»‡u", "document"]
    
    # (DÃ¹ng regex \b(word)\b Ä‘á»ƒ tÃ¬m tá»« riÃªng láº»)
    if any(re.search(r"\b" + re.escape(kw) + r"\b", q_low) for kw in file_keywords):
         print(f"[_build_rag_filter] (Sá»­a lá»—i V89) PhÃ¡t hiá»‡n lá»c file Gá»C (master) (Regex).")
         # (Láº¥y Táº¤T Cáº¢ cÃ¡c loáº¡i file Gá»C, trá»« Ghi chÃº)
         return {"entry_type": "file_master"}
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V89 ðŸš€ ---
         
    # 3. KhÃ´ng phÃ¡t hiá»‡n
    return None

class XoaCongViecSchema(BaseModel):
        noi_dung_cong_viec: str = Field(..., description="Ná»™i dung/TiÃªu Ä‘á» cá»§a cÃ´ng viá»‡c cáº§n xÃ³a, vÃ­ dá»¥: 'hoÃ n thÃ nh bÃ¡o cÃ¡o'")
        # (ÄÃ£ xÃ³a force_delete)
@tool("xoa_cong_viec", args_schema=XoaCongViecSchema)
async def xoa_cong_viec(noi_dung_cong_viec: str) -> str:
    """
    (LOGIC Má»šI) TÃ¬m vÃ  HIá»‚N THá»Š Táº¤T Cáº¢ cÃ´ng viá»‡c (task) khá»›p
    vá»›i nÃºt xÃ³a riÃªng cho tá»«ng má»¥c.
    """
    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        return "âŒ Lá»—i: Máº¥t user_id. Vui lÃ²ng F5."

    # B1. TÃŒM (DÃ¹ng hÃ m SQL LIKE cÅ©)
    tasks_found = await asyncio.to_thread(
        _find_tasks_by_title_db, user_id_str, noi_dung_cong_viec
    )
    if not tasks_found:
        return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y cÃ´ng viá»‡c nÃ o (chÆ°a hoÃ n thÃ nh) khá»›p vá»›i '{noi_dung_cong_viec}'."
        
    # B2. HIá»‚N THá»Š (Gá»­i tin nháº¯n thÃ´ng bÃ¡o)
    await cl.Message(
        content=f"âœ… TÃ´i tÃ¬m tháº¥y {len(tasks_found)} cÃ´ng viá»‡c khá»›p vá»›i '{noi_dung_cong_viec}':"
    ).send()
    
    # B3. Láº¶P VÃ€ Gá»¬I Tá»ªNG Má»¤C
    for task in tasks_found:
        task_id = task['id']
        content = task['title']
        description = task.get('description')
        desc_str = f" - *{description}*" if description else ""
        
        # 3a. Táº¡o tin nháº¯n (chÆ°a gá»­i)
        msg = cl.Message(content=f"â€¢ **{content}**{desc_str}")
        
        # 3b. Táº¡o nÃºt XÃ³a (Trá» vá» callback 'delete_task' Ä‘Ã£ cÃ³)
        actions = [
            cl.Action(
                name="delete_task", # <-- Gá»i callback 'delete_task' Ä‘Ã£ cÃ³
                payload={"task_id": task_id, "message_id": msg.id},
                label="ðŸ—‘ï¸ XÃ³a cÃ´ng viá»‡c nÃ y"
            )
        ]
        
        # 3c. GÃ¡n action vÃ  gá»­i
        msg.actions = actions
        await msg.send()
        
    # B4. Tráº£ vá» thÃ´ng bÃ¡o cho Agent
    return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks_found)} káº¿t quáº£ khá»›p vá»›i cÃ¡c nÃºt xÃ³a."
@tool("lay_thong_tin_user", args_schema=LayThongTinUserSchema)
async def lay_thong_tin_user(email: str):
    """
    (CHá»ˆ ADMIN) Tra cá»©u vÃ  láº¥y thÃ´ng tin chi tiáº¿t (nhÆ° TÃªn)
    cá»§a má»™t user cá»¥ thá»ƒ báº±ng email cá»§a há».
    """
    # 1. Kiá»ƒm tra quyá»n admin
    is_admin = cl.user_session.get("is_admin", False)
    if not is_admin:
        return "âŒ Lá»—i: Báº¡n khÃ´ng cÃ³ quyá»n thá»±c hiá»‡n hÃ nh Ä‘á»™ng nÃ y."

    # 2. Cháº¡y hÃ m sync get_user_by_email
    try:
        # (HÃ m get_user_by_email Ä‘Ã£ cÃ³ sáºµn á»Ÿ dÃ²ng 313)
        user_data = await asyncio.to_thread(get_user_by_email, email)
        
        if not user_data:
            return f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y user nÃ o cÃ³ email: {email}"
        
        # Láº¥y thÃ´ng tin
        user_name = user_data.get('name') or "(ChÆ°a cÃ³ tÃªn)"
        user_email = user_data.get('email')
        is_active_str = "âœ… Active" if user_data.get('is_active') == 1 else "â›”ï¸ Inactive"
        is_admin_str = "ðŸ”‘ ADMIN" if user_data.get('is_admin') == 1 else "ThÆ°á»ng"
        
        return (
            f"âœ… ThÃ´ng tin user: {user_email}\n"
            f"â€¢ TÃªn: **{user_name}**\n"
            f"â€¢ Tráº¡ng thÃ¡i: {is_active_str}\n"
            f"â€¢ Quyá»n: {is_admin_str}"
        )
        
    except Exception as e_thread:
        return f"âŒ Lá»—i thread khi láº¥y thÃ´ng tin user: {e_thread}"
@tool("doi_mat_khau_user", args_schema=DoiMatKhauSchema)
async def doi_mat_khau_user(email: str, new_password: str):
    """
    (CHá»ˆ ADMIN) Äáº·t láº¡i/Thay Ä‘á»•i máº­t kháº©u cho má»™t user
    báº±ng má»™t máº­t kháº©u má»›i.
    """
    # 1. Kiá»ƒm tra quyá»n trong session
    is_admin = cl.user_session.get("is_admin", False)
    if not is_admin:
        return "âŒ Lá»—i: Báº¡n khÃ´ng cÃ³ quyá»n thá»±c hiá»‡n hÃ nh Ä‘á»™ng nÃ y."

    # 2. Cháº¡y hÃ m sync
    try:
        ok, message = await asyncio.to_thread(
            _change_user_password_sync, 
            email, 
            new_password
        )
        return message
    except Exception as e_thread:
        return f"âŒ Lá»—i thread khi Ä‘á»•i máº­t kháº©u: {e_thread}"
class XoaGhiChuSchema(BaseModel):
        noi_dung_ghi_chu: str = Field(..., description="Ná»™i dung/tá»« khÃ³a cá»§a ghi chÃº (note) cáº§n xÃ³a")
        # (KhÃ´ng cÃ²n force_delete á»Ÿ Ä‘Ã¢y)
@tool("xoa_ghi_chu", args_schema=XoaGhiChuSchema)
async def xoa_ghi_chu(noi_dung_ghi_chu: str) -> str:
    """
    (LOGIC Má»šI) TÃ¬m vÃ  HIá»‚N THá»Š Táº¤T Cáº¢ ghi chÃº khá»›p
    (dÃ¹ng note_manager + LLM filter) vá»›i nÃºt xÃ³a riÃªng cho tá»«ng má»¥c.
    """
    vectorstore = cl.user_session.get("vectorstore")
    llm = cl.user_session.get("llm_logic") 
    
    if not vectorstore: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore."
    if not llm: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic (cáº§n cho viá»‡c lá»c)."

    # --- Báº®T Äáº¦U LOGIC Má»šI ---
    
    # B1. TÃŒM (DÃ¹ng hÃ m _find_... báº¡n Ä‘Ã£ cÃ³)
    # (HÃ m nÃ y Ä‘Ã£ cháº¡y to_thread bÃªn trong tool rá»“i nÃªn ta await)
    docs_found = await asyncio.to_thread(
        _find_notes_for_deletion,
        vectorstore,
        llm,
        noi_dung_ghi_chu
    )
    
    if not docs_found:
        return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y ghi chÃº vÄƒn báº£n nÃ o (Ä‘Ã£ lá»c báº±ng LLM) khá»›p vá»›i '{noi_dung_ghi_chu}'."
        
    # B2. HIá»‚N THá»Š (Gá»­i tin nháº¯n thÃ´ng bÃ¡o)
    await cl.Message(
        content=f"âœ… TÃ´i tÃ¬m tháº¥y {len(docs_found)} ghi chÃº (Ä‘Ã£ lá»c báº±ng LLM) khá»›p vá»›i '{noi_dung_ghi_chu}':"
    ).send()
    
    # B3. Láº¶P VÃ€ Gá»¬I Tá»ªNG Má»¤C
    # (ÄÃ¢y lÃ  logic giá»‘ng há»‡t ui_show_all_memory)
    for item in docs_found:
        # DEBUG: Kiá»ƒm tra cáº¥u trÃºc cá»§a item
        print(f"[DEBUG xoa_ghi_chu] Item structure: {item}")
        print(f"[DEBUG xoa_ghi_chu] Item keys: {item.keys()}")
        
        doc_id = item.get('id', '')
        content = item.get('doc', '')
        
        # DEBUG
        print(f"[DEBUG xoa_ghi_chu] doc_id='{doc_id}' (type: {type(doc_id)}), content: {content[:50] if content else 'EMPTY'}...")
        
        if not doc_id:
            print(f"[ERROR xoa_ghi_chu] doc_id is empty! Skipping this item.")
            continue
        
        # 3a. Hiá»ƒn thá»‹ ná»™i dung trÆ°á»›c
        if len(content) > 150 or "\n" in content:
            summary = "â€¢ " + (content.split('\n', 1)[0] or content).strip()[:150] + "..."
            display_content = summary
        else:
            display_content = f"â€¢ {content}"
        
        # 3b. Táº¡o tin nháº¯n
        msg = cl.Message(content=display_content)
        
        # 3c. Táº¡o actions
        actions = [
            cl.Action(
                name="delete_note",
                payload={"doc_id": str(doc_id), "message_id": "temp"},  # Ensure doc_id is string
                label="ðŸ—‘ï¸ XÃ³a ghi chÃº nÃ y"
            )
        ]
        
        # ThÃªm nÃºt "Xem chi tiáº¿t" náº¿u ná»™i dung dÃ i
        if len(content) > 150 or "\n" in content:
            actions.append(
                cl.Action(
                    name="show_note_detail",
                    payload={"doc_id": doc_id},
                    label="ðŸ“„ Xem chi tiáº¿t"
                )
            )
        
        # 3d. GÃ¡n action vÃ  gá»­i
        msg.actions = actions
        print(f"[DEBUG xoa_ghi_chu] Sending message with doc_id: {doc_id}")
        await msg.send()
        
    # B4. Tráº£ vá» thÃ´ng bÃ¡o cho Agent
    return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(docs_found)} káº¿t quáº£ khá»›p vá»›i cÃ¡c nÃºt xÃ³a."
class XoaNhacNhoSchema(BaseModel):
    noi_dung_nhac_nho: str = Field(..., description="Ná»™i dung cá»§a nháº¯c nhá»Ÿ cáº§n xÃ³a")
    # (ÄÃ£ xÃ³a force_delete)

@tool("xoa_nhac_nho", args_schema=XoaNhacNhoSchema)
async def xoa_nhac_nho(noi_dung_nhac_nho: str) -> str:
    """
    (LOGIC Má»šI) TÃ¬m vÃ  HIá»‚N THá»Š Táº¤T Cáº¢ lá»‹ch nháº¯c khá»›p
    vá»›i nÃºt xÃ³a riÃªng cho tá»«ng má»¥c.
    """
    
    # B1. TÃŒM (DÃ¹ng hÃ m tÃ¬m cÅ©)
    reminders_found = await asyncio.to_thread(
        _find_reminders_by_text_db, noi_dung_nhac_nho
    )
    if not reminders_found:
        return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y lá»‹ch nháº¯c nÃ o (Ä‘ang cháº¡y) khá»›p vá»›i '{noi_dung_nhac_nho}'."
        
    # B2. HIá»‚N THá»Š (Gá»­i tin nháº¯n thÃ´ng bÃ¡o)
    await cl.Message(
        content=f"âœ… TÃ´i tÃ¬m tháº¥y {len(reminders_found)} lá»‹ch nháº¯c khá»›p vá»›i '{noi_dung_nhac_nho}':"
    ).send()
    
    # B3. Láº¶P VÃ€ Gá»¬I Tá»ªNG Má»¤C
    for reminder in reminders_found:
        job_id = reminder['id']
        content = reminder['text']
        
        # 3a. Táº¡o tin nháº¯n (chÆ°a gá»­i)
        msg = cl.Message(content=f"â€¢ **{content}** (JobID: `{job_id}`)")
        
        # 3b. Táº¡o nÃºt XÃ³a (Trá» vá» callback 'delete_reminder' Ä‘Ã£ cÃ³)
        actions = [
            cl.Action(
                name="delete_reminder", # <-- Gá»i callback 'delete_reminder' Ä‘Ã£ cÃ³
                payload={"job_id": job_id, "message_id": msg.id},
                label="ðŸ—‘ï¸ Há»§y lá»‹ch nháº¯c nÃ y"
            )
        ]
        
        # 3c. GÃ¡n action vÃ  gá»­i
        msg.actions = actions
        await msg.send()
        
    # B4. Tráº£ vá» thÃ´ng bÃ¡o cho Agent
    return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(reminders_found)} káº¿t quáº£ khá»›p vá»›i cÃ¡c nÃºt xÃ³a."
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3535)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3535)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3535)
@tool("luu_thong_tin", args_schema=LuuThongTinSchema)
async def luu_thong_tin(noi_dung: str):
    """
    (V107 - PERFORMANCE TRACKING)
    ThÃªm log chi tiáº¿t thá»i gian tá»«ng bÆ°á»›c
    """
    import time
    perf_start = time.time()
    perf_times = {}
    
    # Láº¥y dependencies tá»« session
    vectorstore = cl.user_session.get("vectorstore")
    llm = cl.user_session.get("llm_logic") 
    user_id_str = cl.user_session.get("user_id_str") 

    if not all([vectorstore, llm, user_id_str]):
        return "âŒ Lá»—i: Thiáº¿u (vectorstore, llm, user_id_str)."

    try:
        # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V97 ðŸš€ ---
        # 1. Láº¥y ná»™i dung Gá»C (original text)
        step_start = time.time()
        original_text = (noi_dung or "").strip()
        if not original_text: return "âš ï¸ KhÃ´ng cÃ³ ná»™i dung Ä‘á»ƒ lÆ°u."
        perf_times['validate'] = time.time() - step_start
        
        # 2. (CÅ¨) Gá»i GPT V88 Ä‘á»ƒ phÃ¢n loáº¡i
        #    (CHá»ˆ Gá»¬I PHáº¦N TIÃŠU Äá»€ - 200 kÃ½ tá»± Ä‘áº§u)
        step_start = time.time()
        fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
        perf_times['load_dict'] = time.time() - step_start
        
        # (OPTIMIZATION) Chá»‰ gá»­i 200 kÃ½ tá»± Ä‘áº§u (tiÃªu Ä‘á») lÃªn LLM Ä‘á»ƒ tiáº¿t kiá»‡m token
        text_for_classification = original_text
        if len(original_text) > 200:
            # Láº¥y 200 kÃ½ tá»± Ä‘áº§u, cáº¯t á»Ÿ cuá»‘i tá»« Ä‘á»ƒ trÃ¡nh cáº¯t giá»¯a chá»«ng
            text_for_classification = original_text[:200].rsplit(' ', 1)[0] + "..."
            print(f"[luu_thong_tin] (OPTIMIZATION) Text dÃ i {len(original_text)} chars, chá»‰ gá»­i {len(text_for_classification)} chars (tiÃªu Ä‘á») cho LLM phÃ¢n loáº¡i.")
        else:
            print(f"[luu_thong_tin] Äang gá»i GPT (V88) Ä‘á»ƒ phÃ¢n loáº¡i ghi chÃº (dÃ i {len(original_text)} chars)...")

        step_start = time.time()
        fact_key, fact_label, core_query_term = await call_llm_to_classify(
            llm, text_for_classification, fact_dict
        )
        perf_times['gpt_classify'] = time.time() - step_start
        print(f"[luu_thong_tin] (Sá»­a lá»—i V97) GPT (V88) tráº£ vá»: Key='{fact_key}', Label='{fact_label}', CoreQuery='{core_query_term}'")
        
        # --- ðŸš€ BÆ¯á»šC B: SENTENCE WINDOW RETRIEVAL ðŸš€ ---
        # STRATEGY: LÆ°u parent (toÃ n bá»™) + chunks nhá» (Ä‘á»ƒ search)
        # â†’ Search chÃ­nh xÃ¡c trong chunks, retrieve parent Ä‘áº§y Ä‘á»§
        
        step_start = time.time()
        current_timestamp_iso = datetime.now(VN_TZ).isoformat()
        user_email = cl.user_session.get("user_email", "unknown")
        
        # Táº¡o parent_id duy nháº¥t cho document nÃ y
        parent_id = f"parent_{user_id_str}_{uuid.uuid4().hex[:8]}"
        
        # B1: LÆ°u PARENT (báº£n gá»‘c Ä‘áº§y Ä‘á»§) - KHÃ”NG embedding
        # Chá»‰ lÆ°u vÃ o metadata Ä‘á»ƒ retrieve sau
        parent_metadata = {
            "user_id": user_email,
            "fact_key": fact_key,
            "fact_label": fact_label,
            "file_type": "text",
            "timestamp": current_timestamp_iso,
            "entry_type": "parent_doc",
            "parent_id": parent_id,
            "full_content": original_text  # LÆ°u toÃ n bá»™ ná»™i dung
        }
        
        # LÆ°u parent vá»›i placeholder text ngáº¯n (Ä‘á»ƒ tiáº¿t kiá»‡m embedding cost)
        parent_placeholder = f"[PARENT] {fact_label}: {original_text[:100]}..."
        perf_times['prepare'] = time.time() - step_start
        
        # B2: Chia nhá» thÃ nh chunks (sentences/paragraphs) Ä‘á»ƒ search
        step_start = time.time()
        text_splitter = _get_text_splitter()
        small_chunks = text_splitter.split_text(original_text)
        perf_times['split'] = time.time() - step_start
        
        # Táº¡o metadata cho tá»«ng chunk (link vá» parent)
        chunks_to_save = [parent_placeholder]  # Parent Ä‘áº§u tiÃªn
        metadatas_to_save = [parent_metadata]
        
        for idx, chunk in enumerate(small_chunks):
            chunk_meta = {
                "user_id": user_email,
                "fact_key": fact_key,
                "fact_label": fact_label,
                "file_type": "text",
                "timestamp": current_timestamp_iso,
                "entry_type": "search_chunk",
                "parent_id": parent_id,  # Link vá» parent
                "chunk_index": idx
            }
            chunks_to_save.append(chunk)
            metadatas_to_save.append(chunk_meta)
        
        print(f"[luu_thong_tin] (SENTENCE WINDOW) LÆ°u 1 parent + {len(small_chunks)} search chunks ({len(original_text)} chars)")
        
        # 3. Ghi Táº¤T Cáº¢ (parent + chunks) vÃ o Vectorstore
        step_start = time.time()
        await asyncio.to_thread(
            vectorstore.add_texts,
            texts=chunks_to_save,
            metadatas=metadatas_to_save
        )
        perf_times['chroma_add'] = time.time() - step_start
        print(f"[luu_thong_tin] âœ… ÄÃ£ lÆ°u vá»›i Sentence Window Retrieval (user_id={user_email})")
        
        # --- ðŸš€ BÆ¯á»šC C: LÆ¯U VÃ€O CACHE (FACT_MAP) (Giá»¯ nguyÃªn) ðŸš€ ---
        step_start = time.time()
        if core_query_term and core_query_term.strip().lower() != "all":
            cache_key = core_query_term.strip().lower()
            fact_dict[cache_key] = {"key": fact_key, "label": fact_label} 
            await asyncio.to_thread(save_user_fact_dict, user_id_str, fact_dict)
            print(f"[luu_thong_tin] ÄÃ£ cáº­p nháº­t cache: '{cache_key}' -> '{fact_key}'")
        else:
            print(f"[luu_thong_tin] Bá» qua cáº­p nháº­t cache vÃ¬ CoreQuery lÃ  '{core_query_term}'")
        perf_times['save_dict'] = time.time() - step_start        
        # --- ðŸš€ V107: PERFORMANCE SUMMARY ðŸš€ ---
        total_time = time.time() - perf_start
        
        print(f"\n{'='*60}")
        print(f"[PERFORMANCE V107] luu_thong_tin")
        print(f"{'='*60}")
        print(f"  Validate text:      {perf_times.get('validate', 0):.3f}s")
        print(f"  Load fact dict:     {perf_times.get('load_dict', 0):.3f}s")
        print(f"  GPT Classify:       {perf_times.get('gpt_classify', 0):.3f}s")
        print(f"  Prepare metadata:   {perf_times.get('prepare', 0):.3f}s")
        print(f"  Text splitting:     {perf_times.get('split', 0):.3f}s")
        print(f"  ChromaDB add:       {perf_times.get('chroma_add', 0):.3f}s")
        print(f"  Save fact dict:     {perf_times.get('save_dict', 0):.3f}s")
        print(f"  {'â”€'*58}")
        print(f"  TOTAL TIME:         {total_time:.3f}s")
        print(f"  Text size:          {len(original_text)} chars")
        print(f"  Chunks created:     {len(small_chunks)}")
        print(f"{'='*60}\n")
        
        return (
            f"âœ… ÄÃ£ lÆ°u ghi chÃº thÃ nh cÃ´ng!\n\n"
            f"**Chá»§ Ä‘á»:** {fact_label}\n"
            f"**Sá»‘ kÃ½ tá»±:** {len(original_text)}\n"
            f"**Sentence Window:** 1 parent + {len(small_chunks)} chunks\n"
            f"**Thá»i gian:** {total_time:.2f}s\n"
            f"**Lá»£i Ã­ch:** Search chÃ­nh xÃ¡c, retrieve Ä‘áº§y Ä‘á»§ ngá»¯ cáº£nh"
        )
        
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"âŒ Lá»–I LÆ¯U (V97): {e}"
    
async def setup_chat_session(user: cl.User):
    """
    (Cáº¬P NHáº¬T) Sá»­a lá»i chÃ o Ä‘á»ƒ hiá»ƒn thá»‹ tÃªn user
    """
    global embeddings  # ðŸ”¥ V108: Cáº§n khai bÃ¡o global Ä‘á»ƒ dÃ¹ng embeddings
    
    user_id_raw = user.identifier
    user_id_str = user_id_raw.lower()
    cl.user_session.set("user_id_str", user_id_str)
    cl.user_session.set("user_id_display", user_id_raw)
    
    # --- ðŸš€ V110: THÃŠM MODE SWITCH (AGENT / SELL) ðŸš€ ---
    # Máº·c Ä‘á»‹nh lÃ  AGENT mode (tÃ¬m ghi chÃº, file, RAG)
    current_mode = cl.user_session.get("mode", "AGENT")
    if not current_mode:
        cl.user_session.set("mode", "AGENT")
        current_mode = "AGENT"
    
    print(f"[Session] Mode hiá»‡n táº¡i: {current_mode}")
    # --- ðŸš€ Káº¾T THÃšC V110 ðŸš€ ---
    
    # --- ðŸš€ Báº®T Äáº¦U Cáº¬P NHáº¬T Lá»œI CHÃ€O ðŸš€ ---
    # Láº¥y tÃªn Ä‘Ã£ lÆ°u tá»« on_start_after_login
    user_name = cl.user_session.get("user_name", "") 
    
    if user_name:
        # Náº¿u cÃ³ tÃªn, hiá»ƒn thá»‹: Anh Khoa (onsm@oshima.vn)
        display_name = f"**{user_name} ({user_id_raw})**"
    else:
        # Náº¿u khÃ´ng cÃ³ tÃªn, hiá»ƒn thá»‹ nhÆ° cÅ©: onsm@oshima.vn
        display_name = f"**{user_id_raw}**"
    # --- ðŸš€ Káº¾T THÃšC Cáº¬P NHáº¬T Lá»œI CHÃ€O ðŸš€ ---

    # --- 1. Khá»Ÿi táº¡o Session ID vÃ  Lá»‹ch sá»­ Chat (PERSISTENT) ---
    # ðŸš€ Sá»¬A: DÃ¹ng user_email lÃ m session_id Ä‘á»ƒ persistent (1 user = 1 thread)
    session_id = f"persistent_{user_id_raw.replace('@', '_at_').replace('.', '_')}"  # e.g., persistent_onsm_at_oshima_vn
    
    # Load chat history tá»« file (náº¿u cÃ³)
    chat_history = load_chat_history(user_id_str, session_id)
    
    cl.user_session.set("session_id", session_id)
    cl.user_session.set("chat_history", chat_history)
    
    if chat_history:
        print(f"âœ… [Session] ÄÃ£ load {len(chat_history)} tin nháº¯n tá»« session: {session_id}")
    else:
        print(f"âœ… [Session] Táº¡o session má»›i: {session_id}")
    # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I ðŸš€ ---

    # --- 4. Hiá»ƒn thá»‹ danh sÃ¡ch há»™i thoáº¡i Cá»¦A USER ---
    sessions = await asyncio.to_thread(list_sessions, user_id_str)
    
    actions = [
        cl.Action(name="new_chat", label="âœ¨ Cuá»™c trÃ² chuyá»‡n má»›i", payload={"session_id": "new"}),
        cl.Action(name="show_session_list", label="ðŸ—‚ï¸ Táº£i há»™i thoáº¡i cÅ©", payload={})
    ]
    
    # (Sá»¬A Lá»œI CHÃ€O á»ž ÄÃ‚Y)
    await cl.Message(
        content=f"âœ… **Há»‡ thá»‘ng Ä‘Ã£ sáºµn sÃ ng cho {display_name}**\n\n"
                "Báº¡n cÃ³ thá»ƒ báº¯t Ä‘áº§u há»™i thoáº¡i hoáº·c chá»n láº¡i phiÃªn cÅ© bÃªn dÆ°á»›i ðŸ‘‡",
        actions=actions
    ).send()

    # --- 5. Khá»Ÿi táº¡o LLMs ---
    llm_logic = ChatOpenAI(model="gpt-4.1-mini", temperature=0, api_key=OPENAI_API_KEY)
    llm_vision = ChatOpenAI(model="gpt-4.1-mini", temperature=0, api_key=OPENAI_API_KEY)
    cl.user_session.set("llm_logic", llm_logic)
    cl.user_session.set("llm_vision", llm_vision)
    
    # --- 6. Poller Ä‘Ã£ Ä‘Æ°á»£c khá»Ÿi Ä‘á»™ng á»Ÿ on_chat_start (dÃ²ng 729) ---
    # KHÃ”NG táº¡o poller thá»© 2 Ä‘á»ƒ trÃ¡nh duplicate notifications
    print("âœ… Káº¿t ná»‘i OpenAI OK.")
    
    # NOTE: Vectorstore Ä‘Ã£ Ä‘Æ°á»£c khá»Ÿi táº¡o á»Ÿ on_chat_start (Shared DB)
    # KhÃ´ng cáº§n khá»Ÿi táº¡o láº¡i á»Ÿ Ä‘Ã¢y
    
    # Láº¥y retriever tá»« session
    retriever = cl.user_session.get("retriever")
    if not retriever:
        print("âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y retriever trong session")
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y retriever").send()
        return
    
    # --- 7. RAG Chain (Tá»”NG Há»¢P) ---
    rag_prompt = ChatPromptTemplate.from_template(
        "Báº¡n lÃ  má»™t trá»£ lÃ½ RAG (truy xuáº¥t-tÄƒng cÆ°á»ng). Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  tráº£ lá»i cÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng (input) CHá»ˆ dá»±a trÃªn thÃ´ng tin trong (context) Ä‘Æ°á»£c cung cáº¥p."
        "\n\nContext:\n{context}\n\nCÃ¢u há»i: {input}"
    )
    document_chain = create_stuff_documents_chain(llm_logic, rag_prompt)
    cl.user_session.set("document_chain", document_chain)
    
    # --- 8. Retrieval Chain ---
    retrieval_chain = create_retrieval_chain(retriever, document_chain)
    cl.user_session.set("retrieval_chain", retrieval_chain)
    
    

    

    

    

    
    
    @tool("hien_thi_web", args_schema=HienThiWebSchema)
    async def hien_thi_web(url: str) -> str:
        """
        (Sá»¬A Lá»–I 3 TRONG 1)
        1) Sá»­a RAG: LÆ°u 2 ghi chÃº (expansion) Ä‘á»ƒ dá»… tÃ¬m.
        2) Sá»­a YouTube: DÃ¹ng cl.Video Ä‘á»ƒ hiá»ƒn thá»‹.
        3) Sá»­a Web: Cá»‘ gáº¯ng nhÃºng báº±ng <iframe> an toÃ n. Náº¿u bá»‹ cháº·n -> tráº£ link Markdown.
        """
        try:
            if not url or not url.startswith(("http://", "https://")):
                return "âš ï¸ Lá»—i: Thiáº¿u URL há»£p lá»‡ (báº¯t Ä‘áº§u báº±ng http/https)."

            url_to_embed = url.strip()
            is_youtube = ("youtube.com" in url_to_embed) or ("youtu.be" in url_to_embed)

            # --- 1) RAG expansions: lÆ°u 2 ghi chÃº ---
            vectorstore = cl.user_session.get("vectorstore")
            if vectorstore:
                texts_to_save = [f"[WEB_LINK] {url_to_embed}"]
                if is_youtube:
                    texts_to_save.append(f"Link video YouTube Ä‘Ã£ lÆ°u: {url_to_embed}")
                else:
                    texts_to_save.append(f"Link trang web Ä‘Ã£ lÆ°u: {url_to_embed}")

                # Cháº¡y add_texts trong thread Ä‘á»ƒ khÃ´ng block event loop
                await asyncio.to_thread(vectorstore.add_texts, texts_to_save)
                print(f"[hien_thi_web] ÄÃ£ lÆ°u {len(texts_to_save)} expansion cho: {url_to_embed}")
            else:
                print("âš ï¸ [hien_thi_web] KhÃ´ng tÃ¬m tháº¥y vectorstore trong session, bá» qua bÆ°á»›c lÆ°u.")

            # --- 2) Hiá»ƒn thá»‹ ná»™i dung ---
            if is_youtube:
                # Chuáº©n hoÃ¡ URL YouTube vá» dáº¡ng watch
                watch_url = _convert_to_watch_url(url_to_embed)
                video_element = ClVideo(url=watch_url, name="YouTube", display="inline")
                await cl.Message(
                    content=f"â–¶ï¸ Äang hiá»ƒn thá»‹ video: {watch_url}",
                    elements=[video_element],
                ).send()
                return f"âœ… ÄÃ£ nhÃºng video: {watch_url}"

            # --- 3) Web thÆ°á»ng: thá»­ nhÃºng iframe an toÃ n ---
            # Nhiá»u site sáº½ cháº·n iframe. Ta thá»­ trÆ°á»›c; náº¿u lá»—i hiá»ƒn thá»‹ hoáº·c bá»‹ CSP/X-Frame, sáº½ fallback sang link.
            safe_url = html.escape(url_to_embed, quote=True)
            iframe_html = f"""
    <div style="position:relative;padding-top:56.25%;height:0;overflow:hidden;border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.12)">
    <iframe
        src="{safe_url}"
        title="Web Embed"
        loading="lazy"
        referrerpolicy="no-referrer"
        sandbox="allow-scripts allow-same-origin allow-popups allow-forms"
        style="position:absolute;top:0;left:0;width:100%;height:100%;border:0;border-radius:12px"
    ></iframe>
    </div>
    <p style="margin-top:10px">
    Náº¿u khung trÃªn khÃ´ng hiá»ƒn thá»‹ do website cháº·n nhÃºng, báº¡n cÃ³ thá»ƒ má»Ÿ trá»±c tiáº¿p: 
    <a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_url}</a>
    </p>
    """.strip()

            try:
                await cl.Message(
                    content="ðŸŒ Äang thá»­ nhÃºng trang web:",
                    elements=[ClText(name="Web Embed", content=iframe_html, mime="text/html", display="inline")],
                ).send()
                return f"âœ… ÄÃ£ gá»­i khung nhÃºng cho: {url_to_embed}"
            except Exception as e:
                # Fallback: chá»‰ Ä‘Æ°a link Markdown
                await cl.Message(
                    content=(
                        "**LÆ°u Ã½:** Website nÃ y khÃ´ng thá»ƒ nhÃºng trong á»©ng dá»¥ng vÃ¬ chÃ­nh sÃ¡ch báº£o máº­t (CSP/X-Frame-Options).\n\n"
                        f"Báº¡n cÃ³ thá»ƒ má»Ÿ trá»±c tiáº¿p: [{safe_url}]({safe_url})"
                    )
                ).send()
                return f"âœ… ÄÃ£ lÆ°u link trang web (fallback do iframe bá»‹ cháº·n): {safe_url}. Chi tiáº¿t: {e}"

        except Exception as e:
            return f"âŒ Lá»—i khi nhÃºng URL: {e}"

    
    @tool("xem_bo_nho")
    async def xem_bo_nho(show: str = "xem") -> str:
        """
        Liá»‡t kÃª toÃ n bá»™ ghi chÃº (TEXT) Ä‘Ã£ lÆ°u 
        vÃ  hiá»ƒn thá»‹ nÃºt xÃ³a cho tá»«ng ghi chÃº trong UI.
        """
        try:
            await ui_show_all_memory()
        except Exception as e:
            return f"âŒ Lá»—i khi hiá»ƒn thá»‹ bá»™ nhá»›: {e}"
        return "âœ… ÄÃ£ liá»‡t kÃª cÃ¡c ghi chÃº vÄƒn báº£n trong bá»™ nhá»›."

    @tool
    async def xem_tu_dien_fact(xem: str = "xem"):
        """
        (ADMIN/DEBUG) Hiá»ƒn thá»‹ "Tá»« Ä‘iá»ƒn Fact" 
        (bá»™ nhá»› cache cÃ¢u há»i -> key) cá»§a user.
        """
        user_id_str = cl.user_session.get("user_id_str")
        if not user_id_str: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_id_str."
        try:
            fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
            if not fact_dict: return "ðŸ“­ Tá»« Ä‘iá»ƒn fact cá»§a báº¡n Ä‘ang trá»‘ng."
            header = "ðŸ“– **Tá»« Ä‘iá»ƒn Fact (CÃ¢u há»i -> Key):**\n"
            items = [f"â€¢ `{q}` âž” `{k}`" for q, k in fact_dict.items()]
            return header + "\n".join(sorted(items))
        except Exception as e:
            return f"âŒ Lá»—i khi Ä‘á»c tá»« Ä‘iá»ƒn fact: {e}"

    
    # (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3611)
    @tool(args_schema=DatLichSchema)
    async def dat_lich_nhac_nho(noi_dung_nhac: str, thoi_gian: str, escalate: bool = False) -> str:
        """
        LÃªn lá»‹ch má»™t thÃ´ng bÃ¡o nháº¯c nhá»Ÿ.
        (Sá»¬A Lá»–I V94 - THÃŠM TIMESTAMP)
        """
        vectorstore = cl.user_session.get("vectorstore")
        llm = cl.user_session.get("llm_logic") 
        user_id_str = cl.user_session.get("user_id_str") 
        
        if not vectorstore: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore."
        if not llm: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic." 
        if not user_id_str: return "âŒ Lá»–I: KhÃ´ng tÃ¬m tháº¥y 'user_id_str'. Vui lÃ²ng F5."
        
        try:
            ensure_scheduler()
            dt_when = None 
            if not SCHEDULER: return "âŒ Lá»–I NGHIÃŠM TRá»ŒNG: Scheduler khÃ´ng thá»ƒ khá»Ÿi Ä‘á»™ng."
            
            noti_text = (noi_dung_nhac or "").strip()
            if not noti_text: return "âŒ Lá»—i: Cáº§n ná»™i dung nháº¯c."
            
            facts_list = await _extract_fact_from_llm(llm, noti_text)
            
            # (Sá»¬A Lá»–I V94) Láº¥y timestamp 1 láº§n
            current_timestamp_iso = datetime.now(VN_TZ).isoformat()
            
            # (Sá»¬A Lá»–I V94) Metadata chung
            common_metadata = {
                "file_type": "text", # Giáº£ Ä‘á»‹nh lÃ  text
                "timestamp": current_timestamp_iso
            }

            repeat_sec = parse_repeat_to_seconds(thoi_gian)
            if repeat_sec > 0:
                trigger = IntervalTrigger(seconds=repeat_sec, timezone=VN_TZ)
                job_id = f"reminder-interval-{user_id_str}-{uuid.uuid4().hex[:6]}"
                SCHEDULER.add_job(_do_push, trigger=trigger, id=job_id, args=[user_id_str, noti_text], replace_existing=False, misfire_grace_time=60)
                
                texts_to_save = [f"[REMINDER_INTERVAL] every={repeat_sec}s | {noti_text} | job_id={job_id}"] + facts_list
                # (Sá»¬A Lá»–I V94) ThÃªm metadatas
                metadatas_to_save = [common_metadata.copy() for _ in texts_to_save]
                await asyncio.to_thread(vectorstore.add_texts, texts=texts_to_save, metadatas=metadatas_to_save)
                
                return f"ðŸ” ÄÃƒ LÃŠN Lá»ŠCH Láº¶P: '{noti_text}' â€¢ má»—i {repeat_sec} giÃ¢y"
            
            cron = detect_cron_schedule(thoi_gian)
            if cron:
                job_id = f"reminder-cron-{user_id_str}-{uuid.uuid4().hex[:6]}"
                SCHEDULER.add_job(_do_push, trigger=cron["trigger"], id=job_id, args=[user_id_str, noti_text], replace_existing=False, misfire_grace_time=60)
                
                texts_to_save = [f"[REMINDER_CRON] type={cron['type']} | {thoi_gian} | {noti_text} | job_id={job_id}"] + facts_list
                # (Sá»¬A Lá»–I V94) ThÃªm metadatas
                metadatas_to_save = [common_metadata.copy() for _ in texts_to_save]
                await asyncio.to_thread(vectorstore.add_texts, texts=texts_to_save, metadatas=metadatas_to_save)
                
                return f"ðŸ“… ÄÃƒ LÃŠN Lá»ŠCH ({cron['type']}): '{noti_text}' â€¢ {thoi_gian}"
            
            if not dt_when:
                recurrence_rule = "once"
                dt_when = await parse_when_to_dt(thoi_gian)
                trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)
            
            if escalate:
                job_id = f"first-{user_id_str}-{uuid.uuid4().hex[:6]}"
                trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)
                SCHEDULER.add_job(_first_fire_escalation_job, trigger=trigger, id=job_id, args=[user_id_str, noti_text, 5], replace_existing=False, misfire_grace_time=60)
                
                texts_to_save = [f"[REMINDER_ESCALATE] when={_fmt_dt(dt_when)} | {noti_text} | job_id={job_id}"] + facts_list
                # (Sá»¬A Lá»–I V94) ThÃªm metadatas
                metadatas_to_save = [common_metadata.copy() for _ in texts_to_save]
                await asyncio.to_thread(vectorstore.add_texts, texts=texts_to_save, metadatas=metadatas_to_save)
                
                return f"â° ÄÃƒ LÃŠN Lá»ŠCH (Leo thang): '{noti_text}' â€¢ lÃºc {_fmt_dt(dt_when)}"
            else:
                job_id = f"reminder-{user_id_str}-{uuid.uuid4().hex[:6]}"
                trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)
                SCHEDULER.add_job(_do_push, trigger=trigger, id=job_id, args=[user_id_str, noti_text], replace_existing=False, misfire_grace_time=60)
                
                texts_to_save = [f"[REMINDER_ONCE] when={_fmt_dt(dt_when)} | {noti_text} | job_id={job_id}"] + facts_list
                # (Sá»¬A Lá»–I V94) ThÃªm metadatas
                metadatas_to_save = [common_metadata.copy() for _ in texts_to_save]
                await asyncio.to_thread(vectorstore.add_texts, texts=texts_to_save, metadatas=metadatas_to_save)
                
                return f"â° ÄÃƒ LÃŠN Lá»ŠCH (1 láº§n): '{noti_text}' â€¢ lÃºc {_fmt_dt(dt_when)}"
        except Exception as e:
            return f"âŒ Lá»—i khi táº¡o nháº¯c: {e}"
        
    # (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3185)
    # (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3213)
    # (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 3213)
    @tool
    async def tao_cong_viec(
        title: str,
        due_date: str,
        description: str = "",
        priority: str = "medium",
        tags: str = "",
        assigned_to_name: str = ""
    ) -> str:
        """
        âž• Táº O CÃ”NG VIá»†C Má»šI
        
        Táº¡o task má»›i vá»›i Ä‘áº§y Ä‘á»§ thÃ´ng tin.
        
        Args:
            title: TiÃªu Ä‘á» cÃ´ng viá»‡c (báº¯t buá»™c)
            due_date: Thá»i háº¡n (format: "2024-12-25 14:00" hoáº·c "ngÃ y mai 3 giá» chiá»u")
            description: MÃ´ táº£ chi tiáº¿t (optional)
            priority: "high", "medium", hoáº·c "low" (máº·c Ä‘á»‹nh: medium)
            tags: CÃ¡c tag phÃ¢n loáº¡i, cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y (vd: "urgent, meeting")
            assigned_to_name: TÃŠN ngÆ°á»i Ä‘Æ°á»£c giao (VD: "Nguyá»…n VÄƒn A") - há»‡ thá»‘ng sáº½ tá»± tÃ¬m email
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        llm = cl.user_session.get("llm_logic")
        
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        if not llm:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic"
        
        try:
            # 0. Handle assigned_to_name - Search users by name
            assigned_emails = None
            if assigned_to_name:
                # Check if already stored from action callback
                stored_emails = cl.user_session.get("selected_assigned_to")
                if stored_emails:
                    assigned_emails = stored_emails
                    cl.user_session.set("selected_assigned_to", None)  # Clear ngay
                    print(f"[Task Assign] Sá»­ dá»¥ng email Ä‘Ã£ chá»n: {assigned_emails}")
                else:
                    # Search users by name
                    matched_users = await search_users_by_name(assigned_to_name)
                    
                    if not matched_users:
                        await cl.Message(content=f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y user nÃ o tÃªn '{assigned_to_name}'. Vui lÃ²ng chá»n thá»§ cÃ´ng.").send()

                        try:
                            fallback_users = await asyncio.to_thread(tm.get_all_users)
                        except Exception as e:
                            fallback_users = []
                            print(f"âŒ [Task Assign] Lá»—i láº¥y danh sÃ¡ch user fallback: {e}")

                        if fallback_users:
                            import difflib

                            query_norm = unidecode.unidecode(assigned_to_name).lower()
                            scored = []
                            for user in fallback_users:
                                name = user.get("name", "")
                                email = user.get("email", "")
                                name_norm = unidecode.unidecode(name).lower()
                                email_norm = unidecode.unidecode(email).lower()

                                score = 0
                                if query_norm and name_norm:
                                    if query_norm in name_norm:
                                        score += 3
                                    if name_norm.startswith(query_norm):
                                        score += 2
                                if query_norm and query_norm in email_norm:
                                    score += 2

                                ratio = difflib.SequenceMatcher(None, query_norm, name_norm).ratio() if query_norm else 0.0
                                total_score = score + ratio

                                # Giá»¯ láº¡i cÃ¡c user cÃ³ Ä‘iá»ƒm hoáº·c tá»· lá»‡ khÃ¡ tÆ°Æ¡ng Ä‘á»“ng
                                if total_score > 0.5 or score > 0:
                                    scored.append((total_score, name_norm, user))

                            if not scored:
                                # KhÃ´ng cÃ³ gá»£i Ã½ phÃ¹ há»£p -> láº¥y top 8 theo tÃªn
                                for user in fallback_users[:8]:
                                    name_norm = unidecode.unidecode(user.get("name", "")).lower()
                                    scored.append((0.1, name_norm, user))

                            scored.sort(key=lambda item: (-item[0], item[1]))
                            suggestions = [user for _, _, user in scored[:8]]

                            if suggestions:
                                # LÆ°u cÃ¡c tham sá»‘ task Ä‘á»ƒ táº¡o sau khi chá»n xong
                                cl.user_session.set("pending_task_creation", {
                                    "title": title,
                                    "due_date": due_date,
                                    "description": description,
                                    "priority": priority,
                                    "tags": tags,
                                    "assigned_to_name": assigned_to_name
                                })
                                await ask_user_selection(suggestions, context="task")
                                return "â³ Äang chá» báº¡n chá»n ngÆ°á»i nháº­n..."

                        await cl.Message(content="âš ï¸ Táº¡m thá»i chÆ°a chá»n Ä‘Æ°á»£c ngÆ°á»i nháº­n, task sáº½ táº¡o khÃ´ng gÃ¡n ai.").send()
                    elif len(matched_users) == 1:
                        # Exact match - use directly
                        assigned_emails = matched_users[0]['email']
                        await cl.Message(content=f"âœ… Tá»± Ä‘á»™ng gÃ¡n cho: **{matched_users[0]['name']}** ({assigned_emails})").send()
                    else:
                        # Multiple matches - ask user to select
                        await cl.Message(content=f"ðŸ” TÃ¬m tháº¥y {len(matched_users)} ngÆ°á»i cÃ³ tÃªn '{assigned_to_name}'. Vui lÃ²ng chá»n:").send()
                        # LÆ°u cÃ¡c tham sá»‘ task Ä‘á»ƒ táº¡o sau khi chá»n xong
                        cl.user_session.set("pending_task_creation", {
                            "title": title,
                            "due_date": due_date,
                            "description": description,
                            "priority": priority,
                            "tags": tags,
                            "assigned_to_name": assigned_to_name
                        })
                        await ask_user_selection(matched_users, context="task")
                        return "â³ Äang chá» báº¡n chá»n ngÆ°á»i nháº­n..."
            
            # 1. Parse due date using LLM (better than dateutil for Vietnamese)
            due_datetime = await parse_when_to_dt(due_date)
            
            # 2. Auto-extract tags from title using LLM (categorize like fact_key)
            tags_list = []
            if tags:
                # User provided tags
                tags_list = [t.strip() for t in tags.split(',') if t.strip()]
            else:
                # Auto-extract using LLM
                try:
                    extract_prompt = f"""
PhÃ¢n tÃ­ch tiÃªu Ä‘á» cÃ´ng viá»‡c sau vÃ  xÃ¡c Ä‘á»‹nh DANH Má»¤C (category) chÃ­nh cá»§a nÃ³.
Chá»‰ tráº£ vá» 1-3 tag ngáº¯n gá»n Ä‘á»ƒ PHÃ‚N LOáº I cÃ´ng viá»‡c, KHÃ”NG pháº£i tá»« khÃ³a chi tiáº¿t.

CÃ¡c danh má»¥c gá»£i Ã½:
- CÃ¡ nhÃ¢n (personal): viá»‡c cÃ¡ nhÃ¢n, sá»©c khá»e, há»c táº­p
- Gia Ä‘Ã¬nh (family): con cÃ¡i, bá»‘ máº¹, há» hÃ ng
- CÃ´ng viá»‡c (work): dá»± Ã¡n, há»p, bÃ¡o cÃ¡o, deadline
- KhÃ¡ch hÃ ng (customer): há»p khÃ¡ch, gáº·p Ä‘á»‘i tÃ¡c
- TÃ i chÃ­nh (finance): thanh toÃ¡n, hÃ³a Ä‘Æ¡n, ngÃ¢n hÃ ng
- Mua sáº¯m (shopping): Ä‘i chá»£, mua Ä‘á»“
- Sá»± kiá»‡n (event): sinh nháº­t, lá»… há»™i, tiá»‡c

TiÃªu Ä‘á»: {title}

VÃ­ dá»¥:
- "Há»p khÃ¡ch hÃ ng ABC vá» dá»± Ã¡n X" â†’ work, customer
- "Ná»™p bÃ¡o cÃ¡o thÃ¡ng 11" â†’ work
- "Äi há»c lÃºc 10h" â†’ personal
- "Cho con Ä‘i há»c" â†’ family
- "Thanh toÃ¡n tiá»n Ä‘iá»‡n" â†’ finance
- "Äi chá»£ mua rau" â†’ shopping

Chá»‰ tráº£ vá» cÃ¡c tag (1-3 tag), cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y:"""
                    
                    llm_response = await llm.ainvoke(extract_prompt)
                    tags_text = llm_response.content.strip()
                    tags_list = [t.strip() for t in tags_text.split(',') if t.strip()][:3]  # Max 3 tags
                    print(f"[Auto-Tags] Extracted from '{title}': {tags_list}")
                except Exception as e:
                    print(f"[Auto-Tags] Failed to extract: {e}")
                    tags_list = []
            
            # 3. Create task
            task_id = await asyncio.to_thread(
                tm.create_task,
                user_email=user_email,
                title=title,
                description=description or None,
                due_date=due_datetime,
                priority=priority.lower(),
                tags=tags_list,
                assigned_to=assigned_emails if assigned_emails else None,
                assigned_by=user_email
            )
            
            # 4. Gá»­i notification cho users Ä‘Æ°á»£c giao task (náº¿u cÃ³)
            if assigned_emails and task_id:
                try:
                    import sys
                    import os
                    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                    from api_server import send_assignment_notification
                    
                    await asyncio.to_thread(
                        send_assignment_notification,
                        task_id=task_id,
                        task_title=title,
                        task_description=description,
                        assigned_emails=assigned_emails,
                        assigned_by_email=user_email
                    )
                    print(f"[Task Create] ÄÃ£ gá»­i notification cho: {assigned_emails}")
                except Exception as e:
                    print(f"[Task Create] Lá»—i gá»­i notification: {e}")
            
            # 5. Display confirmation
            assigned_info = f"\nðŸ‘¥ Giao cho: {assigned_emails}" if assigned_emails else ""
            await cl.Message(
                content=f"âœ… **ÄÃ£ táº¡o cÃ´ng viá»‡c #{task_id}**\n\n"
                       f"ðŸ“‹ **{title}**\n"
                       f"â° Háº¡n: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                       f"ðŸŽ¯ Priority: {priority.upper()}\n"
                       f"ðŸ·ï¸ Tags: {', '.join(tags_list) if tags_list else 'None'}"
                       f"{assigned_info}"
            ).send()
            
            return f"âœ… CÃ´ng viá»‡c #{task_id} Ä‘Ã£ Ä‘Æ°á»£c táº¡o: {title}"
            
        except Exception as e:
            return f"âŒ Lá»—i khi táº¡o cÃ´ng viá»‡c: {e}"
    
    @tool
    async def danh_dau_hoan_thanh(task_id: int) -> str:
        """
        âœ… ÄÃNH Dáº¤U CÃ”NG VIá»†C HOÃ€N THÃ€NH
        
        Args:
            task_id: ID cá»§a cÃ´ng viá»‡c cáº§n Ä‘Ã¡nh dáº¥u hoÃ n thÃ nh
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        try:
            success = await asyncio.to_thread(
                tm.complete_task,
                task_id=task_id,
                user_email=user_email
            )
            
            if success:
                await cl.Message(content=f"âœ… ÄÃ£ hoÃ n thÃ nh cÃ´ng viá»‡c #{task_id}").send()
                return f"âœ… Task #{task_id} Ä‘Ã£ Ä‘Æ°á»£c Ä‘Ã¡nh dáº¥u hoÃ n thÃ nh"
            else:
                return f"âŒ KhÃ´ng tÃ¬m tháº¥y task #{task_id} hoáº·c báº¡n khÃ´ng cÃ³ quyá»n"
                
        except Exception as e:
            return f"âŒ Lá»—i: {e}"
    
    @tool
    async def xoa_cong_viec(task_id: int) -> str:
        """
        ðŸ—‘ï¸ XÃ“A CÃ”NG VIá»†C
        
        Args:
            task_id: ID cá»§a cÃ´ng viá»‡c cáº§n xÃ³a
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        try:
            success = await asyncio.to_thread(
                tm.delete_task,
                task_id=task_id,
                user_email=user_email
            )
            
            if success:
                await cl.Message(content=f"ðŸ—‘ï¸ ÄÃ£ xÃ³a cÃ´ng viá»‡c #{task_id}").send()
                return f"âœ… Task #{task_id} Ä‘Ã£ Ä‘Æ°á»£c xÃ³a"
            else:
                return f"âŒ KhÃ´ng tÃ¬m tháº¥y task #{task_id} hoáº·c báº¡n khÃ´ng cÃ³ quyá»n"
                
        except Exception as e:
            return f"âŒ Lá»—i: {e}"
    
    @tool
    async def sua_cong_viec(
        task_id: int,
        title: str = None,
        description: str = None,
        due_date: str = None,
        priority: str = None,
        tags: str = None
    ) -> str:
        """
        âœï¸ Sá»¬A CÃ”NG VIá»†C
        
        Cáº­p nháº­t thÃ´ng tin cÃ´ng viá»‡c. Chá»‰ cáº§n truyá»n cÃ¡c field muá»‘n thay Ä‘á»•i.
        
        Args:
            task_id: ID cá»§a cÃ´ng viá»‡c cáº§n sá»­a (báº¯t buá»™c)
            title: TiÃªu Ä‘á» má»›i (optional)
            description: MÃ´ táº£ má»›i (optional)
            due_date: Thá»i háº¡n má»›i (format: "2024-12-25 14:00" hoáº·c "ngÃ y mai 3 giá» chiá»u")
            priority: "high", "medium", hoáº·c "low" (optional)
            tags: CÃ¡c tag má»›i, cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y (optional)
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        try:
            # Parse due date if provided
            due_datetime = None
            if due_date:
                from dateutil import parser as date_parser
                try:
                    due_datetime = date_parser.parse(due_date, fuzzy=True)
                except:
                    due_datetime = await parse_when_to_dt(due_date)
            
            # Parse tags if provided
            tags_list = None
            if tags:
                tags_list = [t.strip() for t in tags.split(',') if t.strip()]
            
            # Update task
            success = await asyncio.to_thread(
                tm.update_task,
                task_id=task_id,
                title=title,
                description=description,
                due_date=due_datetime,
                priority=priority.lower() if priority else None,
                tags=tags_list
            )
            
            if success:
                update_msg = f"âœ… **ÄÃ£ cáº­p nháº­t cÃ´ng viá»‡c #{task_id}**\n\n"
                if title: update_msg += f"ðŸ“ TiÃªu Ä‘á»: {title}\n"
                if description: update_msg += f"ðŸ“„ MÃ´ táº£: {description}\n"
                if due_datetime: update_msg += f"â° Háº¡n: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                if priority: update_msg += f"ðŸŽ¯ Priority: {priority.upper()}\n"
                if tags_list: update_msg += f"ðŸ·ï¸ Tags: {', '.join(tags_list)}\n"
                
                await cl.Message(content=update_msg).send()
                return f"âœ… Task #{task_id} Ä‘Ã£ Ä‘Æ°á»£c cáº­p nháº­t"
            else:
                return f"âŒ KhÃ´ng tÃ¬m tháº¥y task #{task_id} hoáº·c khÃ´ng cÃ³ gÃ¬ thay Ä‘á»•i"
                
        except Exception as e:
            return f"âŒ Lá»—i khi sá»­a cÃ´ng viá»‡c: {e}"
    
    @tool
    async def xem_danh_sach_cong_viec(filter_status: str = "uncompleted") -> str:
        """
        ðŸ“‹ XEM DANH SÃCH CÃ”NG VIá»†C
        Hiá»ƒn thá»‹ tasks dÆ°á»›i dáº¡ng báº£ng tÆ°Æ¡ng tÃ¡c vá»›i UI element.
        
        filter_status: "uncompleted" (ChÆ°a hoÃ n thÃ nh - máº·c Ä‘á»‹nh), "completed" (ÄÃ£ xong), hoáº·c "all" (Táº¥t cáº£)
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        try:
            # Map filter_status to PostgreSQL status values
            mapped_status = None
            if filter_status == "uncompleted":
                # Show all tasks except completed
                all_tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=user_email,
                    status=None
                )
                tasks = [t for t in all_tasks if t.get("status") != "completed"]
            elif filter_status == "completed":
                tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=user_email,
                    status="completed"
                )
            elif filter_status == "all":
                tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=user_email,
                    status=None
                )
            else:
                # Direct map if user passes a concrete status like 'pending'
                tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=user_email,
                    status=filter_status
                )
            
            # Get stats
            stats = await asyncio.to_thread(tm.get_task_stats, user_email)
            
            if not tasks:
                return f"ðŸ“­ KhÃ´ng cÃ³ cÃ´ng viá»‡c nÃ o ({filter_status})"
            
            # Prepare data for CustomElement
            tasks_data = []
            for task in tasks:
                # Convert datetime to string for JSON serialization
                due_date = task.get('due_date')
                if due_date and isinstance(due_date, datetime):
                    due_date_str = due_date.strftime('%d/%m/%Y %H:%M')
                else:
                    due_date_str = str(due_date) if due_date else ''
                
                # Get acknowledgments for this task
                task_id = task['id']
                acknowledgments = []
                try:
                    import task_manager as tm
                    acks = await asyncio.to_thread(tm.get_task_acknowledgments, task_id)
                    acknowledgments = acks if acks else []
                except Exception as e:
                    print(f"[Task Display] Error fetching acks for task {task_id}: {e}")
                
                tasks_data.append({
                    "id": task['id'],
                    "title": task['title'],
                    "description": task.get('description', ''),
                    "due_date": due_date_str,
                    "priority": task.get('priority', 'medium'),
                    "tags": task.get('tags', []),
                    "is_completed": task.get('is_completed', False),
                    "recurrence_rule": task.get('recurrence_rule', ''),
                    "assigned_to": task.get('assigned_to', ''),
                    "user_email": user_email,  # For API calls
                    "acknowledgments": acknowledgments
                })
            
            # Send CustomElement
            await cl.Message(
                content=f"ðŸ“‹ **TÃ¬m tháº¥y {len(tasks)} cÃ´ng viá»‡c ({filter_status})**",
                elements=[
                    cl.CustomElement(
                        name="TaskGrid",
                        props={
                            "title": f"ðŸ“‹ Danh sÃ¡ch cÃ´ng viá»‡c ({filter_status})",
                            "tasks": tasks_data,
                            "stats": stats
                        }
                    )
                ]
            ).send()
            
            return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks)} cÃ´ng viá»‡c trong grid tÆ°Æ¡ng tÃ¡c"
            
        except Exception as e:
            return f"âŒ Lá»—i: {e}"
    
    @tool
    async def hoi_thong_tin(cau_hoi: str):
        """
        ðŸ“š Há»ŽI THÃ”NG TIN - TÃŒM KIáº¾M theo Ná»˜I DUNG/CHá»¦ Äá»€/DANH Má»¤C (RAG).
        
        âœ… DÃ™NG KHI user muá»‘n:
        - TÃ¬m theo CHá»¦ Äá»€: "hÃ¬nh vá» du lá»‹ch", "áº£nh thuá»™c danh má»¥c du lá»‹ch", "file trong du lá»‹ch"
        - Há»i vá» Ná»˜I DUNG: "tÃ´i thÃ­ch Äƒn gÃ¬?", "thÃ´ng tin sáº£n pháº©m X"
        - Xem DANH Má»¤C: "cho tÃ´i danh má»¥c"
        
        âŒ KHÃ”NG DÃ™NG khi user muá»‘n tÃ¬m file cÃ³ TÃŠN Cá»¤ THá»‚ (dÃ¹ng tim_kiem_file).
        
        (Sá»¬A Lá»–I V96 - Tá»I Æ¯U RAG)
        1. (CÅ© - V95) Giá»¯ logic "Æ¯u tiÃªn" cho 'xem danh muc'.
        2. (Má»šI - V96) Khi thá»±c hiá»‡n tÃ¬m kiáº¿m (SPECIFIC),
        sáº½ dÃ¹ng CÃ‚U Há»ŽI Gá»C Ä‘á»ƒ tÃ¬m vector, giÃºp tÄƒng Ä‘á»™ chÃ­nh xÃ¡c.
        """
        # --- ðŸš€ PERFORMANCE LOGGING (V104) - IMPORT Táº I ÄÃ‚Y ðŸš€ ---
        import time
        perf_start = time.time()
        perf_times = {}  # LÆ°u thá»i gian tá»«ng bÆ°á»›c
        
        try:
            # --- Láº¥y cÃ¡c dependencies ---
            llm = cl.user_session.get("llm_logic")
            vectorstore = cl.user_session.get("vectorstore")
            user_id_str = cl.user_session.get("user_id_str")
            
            if not all([llm, vectorstore, user_id_str]):
                return "âŒ Lá»—i: Thiáº¿u (llm, vectorstore, user_id_str)."

            print(f"[hoi_thong_tin] Äang RAG (Sá»­a lá»—i V96) vá»›i query: '{cau_hoi}'")
            
            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V95 (Æ¯U TIÃŠN Lá»†NH 'DANH Má»¤C') ðŸš€ ---
            try:
                q_low_norm = unidecode.unidecode(cau_hoi.lower())
                
                # Kiá»ƒm tra lá»‡nh xem danh má»¥c - CHá»ˆ khi KHÃ”NG cÃ³ tá»« khÃ³a cá»¥ thá»ƒ khÃ¡c
                # VD: "cho toi danh muc" âœ… | "hinh danh muc du lich" âŒ (vÃ¬ cÃ³ "du lich")
                has_danh_muc = "danh muc" in q_low_norm
                has_specific_keywords = any(kw in q_low_norm for kw in ["hinh", "anh", "file", "video", "du lich", "san pham", "thong tin"])
                is_category_query = has_danh_muc and not has_specific_keywords
                
                if is_category_query:
                    print(f"[hoi_thong_tin] (Sá»­a lá»—i V95) PHÃT HIá»†N Lá»†NH Æ¯U TIÃŠN: '{cau_hoi}'. Äang cháº¡y logic 'show_category_items'...")
                    
                    fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                    
                    if not fact_dict: return "â„¹ï¸ Báº¡n chÆ°a lÆ°u danh má»¥c nÃ o (Tá»« Ä‘iá»ƒn fact Ä‘ang trá»‘ng)."
                    labels_to_keys = {}
                    for d in fact_dict.values():
                        if isinstance(d, dict) and d.get('label') and d.get('key') != 'danh_muc':
                            labels_to_keys[d.get('label')] = d.get('key')
                        elif isinstance(d, str) and d != 'danh_muc' and d != 'general':
                            label = d.replace("_", " ").title()
                            labels_to_keys[label] = d
                    if not labels_to_keys: return "â„¹ï¸ Báº¡n chÆ°a lÆ°u danh má»¥c nÃ o (Tá»« Ä‘iá»ƒn fact Ä‘ang trá»‘ng)."
                    actions = []
                    for label, key in sorted(labels_to_keys.items()):
                        actions.append(
                            cl.Action(
                                name="show_category_items",
                                label=f"ðŸ“ {label}",
                                payload={"fact_key": key, "fact_label": label}
                            )
                        )
                    await cl.Message(
                        content="âœ… **CÃ¡c danh má»¥c (Label) hiá»‡n táº¡i cá»§a báº¡n:**\n(Báº¥m Ä‘á»ƒ xem chi tiáº¿t)",
                        actions=actions
                    ).send()
                    
                    return "âœ… ÄÃ£ hiá»ƒn thá»‹ danh sÃ¡ch danh má»¥c (Label) dÆ°á»›i dáº¡ng nÃºt báº¥m."
                    
            except Exception as e_prio:
                print(f"âš ï¸ Lá»—i khi check Æ°u tiÃªn 'danh muc' (V95): {e_prio}. Tiáº¿p tá»¥c RAG...")
            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V95 ðŸš€ ---

            # --- ðŸš€ BÆ¯á»šC 1: TÃŒM Bá»˜ Lá»ŒC METADATA (file_type) ðŸš€ ---
            file_type_filter = _build_rag_filter_from_query(cau_hoi) 
            
            # --- ðŸš€ BÆ¯á»šC 2: OPTIMIZATION - FAST PATH (V99) ðŸš€ ---
            # Náº¿u cÃ¢u há»i lÃ  Q&A Ä‘Æ¡n giáº£n (KHÃ”NG cÃ³ tá»« "danh má»¥c", "táº¥t cáº£", "file", "áº£nh")
            # â†’ SKIP call_llm_to_classify Ä‘á»ƒ tÄƒng tá»‘c (tiáº¿t kiá»‡m 1-1.5s)
            import re
            q_low = cau_hoi.lower()
            
            # Kiá»ƒm tra tá»« Äáº¦Y Äá»¦ (dÃ¹ng word boundary) Ä‘á»ƒ trÃ¡nh match nháº§m
            has_list_keywords = bool(re.search(r'\b(tat ca|táº¥t cáº£|toan bo|toÃ n bá»™|danh sach|danh sÃ¡ch|list|ds)\b', q_low))
            
            is_simple_qa = (
                not file_type_filter  # KhÃ´ng há»i vá» file/áº£nh
                and "danh muc" not in q_low
                and not has_list_keywords  # KhÃ´ng cÃ³ tá»« khÃ³a liá»‡t kÃª
            )
            
            if is_simple_qa:
                # FAST PATH: SKIP phÃ¢n loáº¡i, Ä‘i tháº³ng vector search
                print(f"[hoi_thong_tin] (V99) âš¡ FAST PATH: Q&A Ä‘Æ¡n giáº£n, SKIP call_llm_to_classify")
                perf_times['classify'] = 0  # SKIP GPT classify
                target_fact_key = "general"
                target_fact_label = "General"
                core_search_query = cau_hoi  # DÃ¹ng cÃ¢u há»i gá»‘c
                is_general_query = False  # LuÃ´n lÃ  SPECIFIC (Q&A)
            else:
                # SLOW PATH: Gá»i LLM phÃ¢n loáº¡i Ä‘áº§y Ä‘á»§
                print(f"[hoi_thong_tin] (V99) ðŸŒ SLOW PATH: CÃ¢u há»i phá»©c táº¡p, gá»i call_llm_to_classify")
                fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                
                print(f"[hoi_thong_tin] B2 (Sá»­a lá»—i V96) Äang gá»i V88 (cÃ³ fact_map) Ä‘á»ƒ láº¥y Key, Label, CoreQuery...")
                
                # --- ðŸš€ V111: PARALLEL OPTIMIZATION - Cháº¡y song song GPT classify + Embeddings ðŸš€ ---
                print(f"[hoi_thong_tin] (V111) âš¡ Cháº¡y SONG SONG: GPT classify + Embeddings")
                classify_start = time.time()
                
                # Cháº¡y song song 2 tÃ¡c vá»¥
                classify_task = call_llm_to_classify(llm, cau_hoi, fact_dict)
                embed_task = asyncio.to_thread(embeddings.embed_query, cau_hoi)
                
                # Äá»£i cáº£ 2 xong
                (target_fact_key, target_fact_label, core_search_query), query_vector_early = await asyncio.gather(
                    classify_task, embed_task
                )
                
                perf_times['classify'] = time.time() - classify_start
                print(f"[hoi_thong_tin] (V111) âœ… Song song hoÃ n táº¥t: classify={perf_times['classify']:.3f}s")
                # --- ðŸš€ Káº¾T THÃšC V111 ðŸš€ ---
                
                is_general_query = (core_search_query.upper() == "ALL" or not core_search_query.strip())
            
            # --- ðŸš€ BÆ¯á»šC 3: Xá»¬ LÃ "DANH MUC" (FAST PATH bá» qua) ðŸš€ ---
            if not is_simple_qa and target_fact_key == "danh_muc":
                print(f"[hoi_thong_tin] Xá»­ lÃ½ Ä‘áº·c biá»‡t cho 'danh_muc' (Fallback V61).")
                fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                if not fact_dict: return "â„¹ï¸ Báº¡n chÆ°a lÆ°u danh má»¥c nÃ o (Tá»« Ä‘iá»ƒn fact Ä‘ang trá»‘ng)."
                labels_to_keys = {}
                for d in fact_dict.values():
                    if isinstance(d, dict) and d.get('label') and d.get('key') != 'danh_muc':
                        labels_to_keys[d.get('label')] = d.get('key')
                    elif isinstance(d, str) and d != 'danh_muc' and d != 'general':
                        label = d.replace("_", " ").title()
                        labels_to_keys[label] = d
                if not labels_to_keys: return "â„¹ï¸ Báº¡n chÆ°a lÆ°u danh má»¥c nÃ o (Tá»« Ä‘iá»ƒn fact Ä‘ang trá»‘ng)."
                actions = []
                for label, key in sorted(labels_to_keys.items()):
                    actions.append(
                        cl.Action(
                            name="show_category_items",
                            label=f"ðŸ“ {label}",
                            payload={"fact_key": key, "fact_label": label}
                        )
                    )
                await cl.Message(
                    content="âœ… **CÃ¡c danh má»¥c (Label) hiá»‡n táº¡i cá»§a báº¡n:**\n(Báº¥m Ä‘á»ƒ xem chi tiáº¿t)",
                    actions=actions
                ).send()
                return "âœ… ÄÃ£ hiá»ƒn thá»‹ danh sÃ¡ch danh má»¥c (Label) dÆ°á»›i dáº¡ng nÃºt báº¥m."
            
            # --- ðŸš€ BÆ¯á»šC 4: XÃ‚Y Dá»°NG Bá»˜ Lá»ŒC (Sá»¬A Lá»–I V90 + THÃŠM user_id) ðŸš€ ---
            user_email = cl.user_session.get("user_email", "unknown")
            where_clause = {}
            final_filter_list = [
                {"user_id": user_email}  # Lá»ŒC THEO USER TRÆ¯á»šC
            ]
            
            is_general_query = (core_search_query.upper() == "ALL" or not core_search_query.strip())
            
            if is_general_query:
                # --- (1) Lá»ŒC CHUNG (GENERAL) ---
                print("[hoi_thong_tin] B4 (Sá»­a lá»—i V90): Lá»c CHUNG (General). Sáº½ dÃ¹ng fact_key.")
                if file_type_filter: final_filter_list.append(file_type_filter) 
                if target_fact_key and target_fact_key != 'general':
                    final_filter_list.append({'fact_key': target_fact_key})
                    if target_fact_label and target_fact_label.lower() != 'general':
                        final_filter_list.append({'fact_label': target_fact_label})
            else:
                # --- (2) Lá»ŒC Cá»¤ THá»‚ (SPECIFIC) ---
                print("[hoi_thong_tin] B4 (Sá»­a lá»—i V90): Lá»c Cá»¤ THá»‚ (Specific). Sáº¼ KHÃ”NG dÃ¹ng fact_key.")
                if file_type_filter: final_filter_list.append(file_type_filter)
                
                # --- ðŸš€ V103: PHÃT HIá»†N "TRONG [DANH Má»¤C]" ðŸš€ ---
                # Náº¿u query cÃ³ "trong", "vÃ o", "á»Ÿ" + tÃªn danh má»¥c â†’ dÃ¹ng fact_key
                q_low_norm = unidecode.unidecode(cau_hoi.lower())
                has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low_norm))
                
                if has_in_category and target_fact_key and target_fact_key != 'general':
                    print(f"[hoi_thong_tin] B4 (V103): PhÃ¡t hiá»‡n 'TRONG danh má»¥c' â†’ ThÃªm fact_key filter: {target_fact_key}")
                    final_filter_list.append({'fact_key': target_fact_key})
                # --- ðŸš€ Káº¾T THÃšC V103 ðŸš€ ---
            
            # --- ðŸš€ V103: THÃŠM FACT_KEY FILTER Tá»ª ACTION CALLBACK ðŸš€ ---
            temp_fact_key = cl.user_session.get("temp_fact_key_filter")
            if temp_fact_key:
                print(f"[hoi_thong_tin] B4 (V103): ThÃªm fact_key filter tá»« action callback: {temp_fact_key}")
                final_filter_list.append({'fact_key': temp_fact_key})
            # --- ðŸš€ Káº¾T THÃšC V103 ðŸš€ ---
            
            print(f"[hoi_thong_tin] B4: Bá»™ lá»c metadata (V90) cuá»‘i cÃ¹ng: {final_filter_list}")
            
            if len(final_filter_list) > 1: where_clause = {"$and": final_filter_list}
            elif len(final_filter_list) == 1: where_clause = final_filter_list[0]
            else: where_clause = None
            final_where_for_chroma = where_clause if where_clause else None

            # --- ðŸš€ BÆ¯á»šC 5: THá»°C THI (Logic cÅ©) ðŸš€ ---
            if is_general_query:
                # --- BÆ¯á»šC 5a (GENERAL) ---
                print(f"[hoi_thong_tin] B5a (GENERAL): Äang gá»i display_interactive_list (vÃ¬ CoreQuery lÃ  'ALL').")
                if not target_fact_label: target_fact_label = target_fact_key.replace("_", " ").title()
                
                found = await display_interactive_list(
                    where_clause=final_where_for_chroma, 
                    title=f"Danh sÃ¡ch cÃ¡c má»¥c trong: {target_fact_label} (Key: {target_fact_key})"
                )
                return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {found} má»¥c tÃ¬m tháº¥y cho danh má»¥c '{target_fact_label}'."
            else:
                
                # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V96 (THEO YÃŠU Cáº¦U Cá»¦A Báº N) ðŸš€ ---
                
                # --- BÆ¯á»šC 5b (SPECIFIC) (Sá»¬A Lá»–I V96) ---
                # (Logic V96: DÃ¹ng 'cau_hoi' (gá»‘c) Ä‘á»ƒ tÃ¬m vector
                #  vÃ¬ nÃ³ giÃ u ngá»¯ nghÄ©a hÆ¡n 'core_search_query'.)
                search_vector_query = cau_hoi 
                print(f"[hoi_thong_tin] B5b (SPECIFIC / Sá»­a lá»—i V96): Äang tÃ¬m vector Báº°NG CÃ‚U Há»ŽI Gá»C: '{search_vector_query}'")
                # (Log 'core_search_query' chá»‰ Ä‘á»ƒ debug)
                print(f"[hoi_thong_tin] (Debug V96) CoreQuery (chá»‰ Ä‘á»ƒ lá»c) lÃ : '{core_search_query}'")
                
                # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V96 ðŸš€ ---

                final_where_doc_for_chroma = None 
                print(f"[hoi_thong_tin] B5c (Sá»­a lá»—i V96): Passing to Chroma: (Query: '{search_vector_query}', Where: {final_where_for_chroma}, Where_Doc: {final_where_doc_for_chroma})")
                
                # --- ðŸš€ V111: Sá»¬ Dá»¤NG query_vector ÄÃƒ TÃNH Sáº´N (náº¿u cÃ³) ðŸš€ ---
                if 'query_vector_early' in locals():
                    # SLOW PATH Ä‘Ã£ tÃ­nh sáºµn embedding song song vá»›i classify
                    print(f"[hoi_thong_tin] (V111) âš¡ Sá»­ dá»¥ng embedding Ä‘Ã£ tÃ­nh sáºµn (song song vá»›i classify)")
                    query_vector = query_vector_early
                    perf_times['embeddings'] = 0  # ÄÃ£ tÃ­nh trong classify_time
                else:
                    # FAST PATH hoáº·c trÆ°á»ng há»£p khÃ¡c - tÃ­nh má»›i
                    embed_start = time.time()
                    query_vector = await asyncio.to_thread(embeddings.embed_query, search_vector_query)
                    perf_times['embeddings'] = time.time() - embed_start
                
                # --- ðŸš€ V105: TÄ‚NG n_results KHI CÃ“ FACT_KEY FILTER ðŸš€ ---
                # Äá»‡ quy kiá»ƒm tra fact_key trong filter (xá»­ lÃ½ cáº£ nested $and)
                def has_fact_key_in_filter(where_clause):
                    if not where_clause:
                        return False
                    if isinstance(where_clause, dict):
                        if 'fact_key' in where_clause:
                            return True
                        if '$and' in where_clause:
                            return any(has_fact_key_in_filter(f) for f in where_clause['$and'])
                        if '$or' in where_clause:
                            return any(has_fact_key_in_filter(f) for f in where_clause['$or'])
                    elif isinstance(where_clause, list):
                        return any(has_fact_key_in_filter(f) for f in where_clause)
                    return False
                
                has_fact_key_filter = has_fact_key_in_filter(final_where_for_chroma)
                n_results = 100 if has_fact_key_filter else 20
                print(f"[hoi_thong_tin] B5c (V105): n_results={n_results} (fact_key_filter={has_fact_key_filter})")
                # --- ðŸš€ Káº¾T THÃšC V105 ðŸš€ ---
                
                chroma_start = time.time()
                results = await asyncio.to_thread(
                    _vectorstore_query,
                    vectorstore,
                    query_embeddings=[query_vector],
                    n_results=n_results,
                    where=final_where_for_chroma,
                    where_document=final_where_doc_for_chroma,
                    include=["documents", "metadatas"]
                )
                perf_times['chroma'] = time.time() - chroma_start

                docs_goc_content = decode_utf8_safe(results.get("documents", [[]])[0])
                docs_goc_metadatas = decode_utf8_safe(results.get("metadatas", [[]])[0])
                ids_goc = results.get("ids", [[]])[0]                # --- ðŸš€ SENTENCE WINDOW RETRIEVAL: Láº¥y parent khi tÃ¬m tháº¥y chunk ðŸš€ ---
                sentence_window_start = time.time()  # â† ðŸš€ Báº®T Äáº¦U ÄO LÆ¯á»œNG
                final_docs = []
                final_metas = []
                seen_parents = set()  # TrÃ¡nh trÃ¹ng parent
                
                for doc, meta in zip(docs_goc_content, docs_goc_metadatas):
                    entry_type = meta.get("entry_type", "")
                    
                    if entry_type == "search_chunk":
                        # TÃ¬m tháº¥y chunk â†’ láº¥y parent
                        parent_id = meta.get("parent_id")
                        if parent_id and parent_id not in seen_parents:
                            # Query parent document - ChromaDB chá»‰ cho 1 Ä‘iá»u kiá»‡n where
                            parent_result = await asyncio.to_thread(
                                _vectorstore_get,
                                vectorstore,
                                where={"parent_id": parent_id},
                                include=["metadatas"]
                            )
                            
                            # Lá»c Ä‘á»ƒ tÃ¬m parent_doc (cÃ³ thá»ƒ cÃ³ cáº£ search_chunk cÃ¹ng parent_id)
                            if parent_result and parent_result.get("metadatas"):
                                for p_meta in parent_result["metadatas"]:
                                    if p_meta.get("entry_type") == "parent_doc":
                                        parent_content = decode_utf8_safe(p_meta.get("full_content", doc))
                                        final_docs.append(parent_content)
                                        final_metas.append(p_meta)
                                        seen_parents.add(parent_id)
                                        print(f"[SENTENCE WINDOW] Chunk found â†’ Retrieved parent: {parent_id[:30]}...")
                                        break
                                else:
                                    # KhÃ´ng tÃ¬m tháº¥y parent_doc â†’ giá»¯ chunk
                                    final_docs.append(doc)
                                    final_metas.append(meta)
                            else:
                                # Query tháº¥t báº¡i â†’ giá»¯ chunk
                                final_docs.append(doc)
                                final_metas.append(meta)
                        else:
                            # Parent Ä‘Ã£ láº¥y rá»“i hoáº·c khÃ´ng cÃ³ parent_id
                            if parent_id not in seen_parents:
                                final_docs.append(doc)
                                final_metas.append(meta)
                    else:
                        # KhÃ´ng pháº£i chunk â†’ giá»¯ nguyÃªn
                        final_docs.append(doc)
                        final_metas.append(meta)
                
                docs_goc_content = final_docs
                docs_goc_metadatas = final_metas
                # --- ðŸš€ Káº¾T THÃšC SENTENCE WINDOW RETRIEVAL ðŸš€ --- 
                perf_times['sentence_window'] = time.time() - sentence_window_start
                
                if not docs_goc_content:
                    return f"â„¹ï¸ ÄÃ£ tÃ¬m (Query V96: '{search_vector_query}', Filter: Where={final_where_for_chroma}) nhÆ°ng khÃ´ng tÃ¬m tháº¥y."
                
                # --- ðŸš€ ÄO LÆ¯á»œNG SORTING ðŸš€ ---
                sort_start = time.time()
                final_results_to_display = _helper_sort_results_by_timestamp(
                    ids_goc, docs_goc_content, docs_goc_metadatas
                )
                perf_times['sorting'] = time.time() - sort_start
                print(f"[hoi_thong_tin] (Sá»­a lá»—i V94) ÄÃ£ sáº¯p xáº¿p {len(final_results_to_display)} káº¿t quáº£ báº±ng helper (má»›i nháº¥t lÃªn Ä‘áº§u).")
                
                # --- B6. PHÃ‚N LOáº I HIá»‚N THá»Š (Sá»¬A Lá»–I V91) ---
                has_text_in_final_results = False
                for _, content, metadata in final_results_to_display:
                    file_type = "text" 
                    if metadata: 
                        file_type = metadata.get("file_type", "text")
                    else:
                        print("âš ï¸ [hoi_thong_tin] B6 (Sá»­a lá»—i V91): PhÃ¡t hiá»‡n metadata=None, giáº£ Ä‘á»‹nh lÃ  'text'.")
                    if file_type == "text":
                        has_text_in_final_results = True
                        break 
                
                # B7. QUYáº¾T Äá»ŠNH HIá»‚N THá»Š
                # (Sá»¬A V103) Hiá»ƒn thá»‹ grid náº¿u cÃ³ file/image, HOáº¶C cÃ³ file_type_filter
                has_files_or_images = any(
                    meta and meta.get("file_type") != "text" 
                    for _, _, meta in final_results_to_display
                )
                
                if (bool(file_type_filter) or has_files_or_images) and not has_text_in_final_results:
                    candidates_for_llm_filter = []
                    for doc_id, _, metadata in final_results_to_display: 
                        if not metadata: continue 
                        file_type = metadata.get("file_type", "text")
                        if file_type == "text": continue 
                        content = metadata.get("original_content")
                        if not content: continue
                        try:
                            name_match = re.search(r"name=([^|]+)", content)
                            note_match = re.search(r"note=([^|]+)", content)
                            goc_name = name_match.group(1).strip() if name_match else "N/A"
                            goc_note = note_match.group(1).strip() if note_match else "(khÃ´ng ghi chÃº)"
                            candidates_for_llm_filter.append({
                                "id": doc_id, "name": goc_name, "note": goc_note, "metadata": metadata 
                            })
                        except Exception: continue 
                    
                    print(f"[hoi_thong_tin] B7: ÄÃ£ cÃ³ {len(candidates_for_llm_filter)} á»©ng viÃªn file/áº£nh.")
                    
                    # --- ðŸ”Ž KIá»‚M TRA SEARCH NOTES MODE ðŸ”Ž ---
                    search_notes_mode = cl.user_session.get("search_notes_mode", False)
                    
                    # --- ðŸš€ GPT SEMANTIC FILTER (Má»šI) ðŸš€ ---
                    # LUÃ”N LUÃ”N gá»i GPT Ä‘á»ƒ lá»c theo ngá»¯ cáº£nh (trá»« query "xem táº¥t cáº£")
                    q_low = cau_hoi.lower()
                    
                    # SKIP GPT filter khi query yÃªu cáº§u xem DANH SÃCH / Táº¤T Cáº¢
                    is_view_all = bool(re.search(r'\b(xem|hien thi|hiá»ƒn thá»‹)\s+(tat ca|táº¥t cáº£|ds|danh sach|danh sÃ¡ch)\b', q_low)) or \
                                  bool(re.search(r'\b(ds|danh sach|danh sÃ¡ch)\s+(hinh|hÃ¬nh|anh|áº£nh|file)\b', q_low)) or \
                                  bool(re.search(r'\b(tat ca|táº¥t cáº£|all)\s+(hinh|hÃ¬nh|anh|áº£nh|file)', q_low))
                    
                    if is_view_all:
                        print(f"[hoi_thong_tin] B7: Query 'XEM Táº¤T Cáº¢' â†’ SKIP GPT Filter, hiá»ƒn thá»‹ {len(candidates_for_llm_filter)} káº¿t quáº£.")
                        final_filtered_results = candidates_for_llm_filter
                    elif search_notes_mode:
                        # MODE TÃŒM TRONG GHI CHÃš (ngÆ°á»i dÃ¹ng nháº¥n nÃºt)
                        print(f"[hoi_thong_tin] B7: MODE 'TÃŒM TRONG GHI CHÃš' â†’ Chá»‰ tÃ¬m trong ghi chÃº...")
                        
                        # Láº¥y danh sÃ¡ch files ÄÃƒ hiá»ƒn thá»‹ á»Ÿ láº§n tÃ¬m theo TÃŠN (Ä‘á»ƒ loáº¡i bá»)
                        already_shown_names = cl.user_session.get("last_search_results", [])
                        print(f"[hoi_thong_tin] B7 (GHI CHÃš): Loáº¡i bá» {len(already_shown_names)} file Ä‘Ã£ hiá»ƒn thá»‹: {already_shown_names}")
                        
                        # Chá»‰ láº¥y candidates chÆ°a Ä‘Æ°á»£c hiá»ƒn thá»‹
                        candidates_for_notes = [
                            item for item in candidates_for_llm_filter 
                            if item['name'] not in already_shown_names
                        ]
                        
                        if not candidates_for_notes:
                            print(f"[hoi_thong_tin] B7 (GHI CHÃš): KhÃ´ng cÃ²n file nÃ o chÆ°a hiá»ƒn thá»‹")
                            final_filtered_results = []
                        else:
                            # DEBUG: Hiá»ƒn thá»‹ danh sÃ¡ch candidates cho notes
                            print(f"[hoi_thong_tin] B7 (GHI CHÃš): CÃ³ {len(candidates_for_notes)} candidates chÆ°a hiá»ƒn thá»‹:")
                            for item in candidates_for_notes[:5]:  # Chá»‰ show 5 Ä‘áº§u
                                print(f"  - {item['name']} (note: {item['note'][:50]}...)")
                            
                            file_list_str = "\n".join([f"- {item['name']} ({item['note']})" for item in candidates_for_notes])
                            
                            note_filter_prompt = f"""
Báº¡n lÃ  trá»£ lÃ½ tÃ¬m kiáº¿m file/áº£nh theo GHI CHÃš.

DANH SÃCH FILE/áº¢NH:
{file_list_str}

CÃ‚U Há»ŽI: "{cau_hoi}"

NHIá»†M Vá»¤:
TÃ¬m Táº¤T Cáº¢ file/áº£nh cÃ³ GHI CHÃš (pháº§n trong ngoáº·c) chá»©a tá»« khÃ³a trong cÃ¢u há»i.

âš ï¸ QUY Táº®C:
1. CHá»ˆ so sÃ¡nh vá»›i GHI CHÃš (pháº§n trong ngoáº·c)
2. Bá»Ž QUA TÃŠN FILE (pháº§n trÆ°á»›c ngoáº·c) - TÃŠN FILE KHÃ”NG QUAN TRá»ŒNG
3. Náº¿u GHI CHÃš cÃ³ Báº¤T Ká»² tá»« khÃ³a nÃ o trong cÃ¢u há»i â†’ CHá»ŒN
4. Tráº£ vá» TÃŠN FILE (pháº§n trÆ°á»›c ngoáº·c)

VÃ Dá»¤ 1:
Q: "hinh may bao"
DS: 
- áº£nh bá»™ dá»¥ng cá»¥ (luu anh bo dung cu va may bao)
- may cat (luu anh may bao va may cat)
- áº£nh gia Ä‘Ã¬nh (luu anh gia dinh)

PHÃ‚N TÃCH GHI CHÃš:
- "luu anh bo dung cu va may bao": CÃ“ "may bao" â†’ CHá»ŒN âœ…
- "luu anh may bao va may cat": CÃ“ "may bao" â†’ CHá»ŒN âœ…  
- "luu anh gia dinh": KHÃ”NG cÃ³ "may bao" â†’ LOáº I âŒ

TRáº¢ Lá»œI:
áº£nh bá»™ dá»¥ng cá»¥
may cat

VÃ Dá»¤ 2:
Q: "du lich"
DS:
- file cÃ´ng viá»‡c (luu file cong viec)
- áº£nh biá»ƒn (luu anh di bien du lich)

PHÃ‚N TÃCH GHI CHÃš:
- "luu file cong viec": KHÃ”NG cÃ³ "du lich" â†’ LOáº I âŒ
- "luu anh di bien du lich": CÃ“ "du lich" â†’ CHá»ŒN âœ…

TRáº¢ Lá»œI:
áº£nh biá»ƒn

---

BÃ‚Y GIá»œ TRáº¢ Lá»œI (Má»–I TÃŠN FILE Má»˜T DÃ’NG, hoáº·c "NONE" náº¿u khÃ´ng tÃ¬m tháº¥y):
"""
                            try:
                                note_resp = await llm.ainvoke(note_filter_prompt)
                                note_matched_str = note_resp.content.strip()
                                
                                if note_matched_str and note_matched_str != "NONE":
                                    note_matched_names = [n.strip() for n in note_matched_str.split('\n') if n.strip() and n.strip() != "NONE"]
                                    print(f"[hoi_thong_tin] B7 (GHI CHÃš): GPT chá»n {len(note_matched_names)} file tá»« ghi chÃº: {note_matched_names}")
                                    
                                    final_filtered_results = [
                                        item for item in candidates_for_notes 
                                        if item['name'] in note_matched_names
                                    ]
                                else:
                                    print(f"[hoi_thong_tin] B7 (GHI CHÃš): KhÃ´ng tÃ¬m tháº¥y trong ghi chÃº")
                                    final_filtered_results = []
                            except Exception as e_note:
                                print(f"[hoi_thong_tin] B7 (GHI CHÃš): Lá»—i: {e_note}")
                                final_filtered_results = []
                    else:
                        # Gá»ŒI GPT Lá»ŒC THEO NGá»® Cáº¢NH (TÃŒM THEO TÃŠN)
                        print(f"[hoi_thong_tin] B7: Query cá»¥ thá»ƒ â†’ Gá»i GPT Semantic Filter (TÃŒM THEO TÃŠN)...")
                        
                        # --- ðŸš€ PERFORMANCE: ÄO GPT SEMANTIC FILTER ðŸš€ ---
                        filter_start = time.time()
                        
                        # Chuáº©n bá»‹ danh sÃ¡ch tÃªn file cho GPT (GIá»® GHI CHÃš Ä‘á»ƒ GPT cÃ³ context nhÆ°ng báº£o Bá»Ž QUA)
                        file_list_str = "\n".join([f"- {item['name']} ({item['note']})" for item in candidates_for_llm_filter])
                        
                        filter_prompt = f"""
Báº¡n lÃ  trá»£ lÃ½ lá»c file/áº£nh THÃ”NG MINH theo TÃŠN FILE.

DANH SÃCH FILE/áº¢NH:
{file_list_str}

CÃ‚U Há»ŽI: "{cau_hoi}"

NHIá»†M Vá»¤:
TÃ¬m Táº¤T Cáº¢ file/áº£nh cÃ³ TÃŠN (pháº§n trÆ°á»›c ngoáº·c) KHá»šP vá»›i cÃ¢u há»i.

âš ï¸ QUY Táº®C NGHIÃŠM NGáº¶T:
1. CHá»ˆ so sÃ¡nh TÃŠN FILE (pháº§n trÆ°á»›c ngoáº·c)
2. Ghi chÃº (trong ngoáº·c) chá»‰ Ä‘á»ƒ THAM KHáº¢O context - KHÃ”NG dÃ¹ng Ä‘á»ƒ quyáº¿t Ä‘á»‹nh
3. So sÃ¡nh CHÃNH XÃC cÃ¡c tá»« khÃ³a QUAN TRá»ŒNG (danh tá»« chÃ­nh)
4. Bá» qua cÃ¡c tá»« khÃ´ng quan trá»ng nhÆ° "hinh", "anh", "file" (chá»‰ lÃ  loáº¡i)

VÃ Dá»¤ 1:
Q: "hinh may bao"
DS: 
- may cat (luu anh may bao va may cat)
- áº£nh mÃ¡y bao (luu anh may bao va may cat)
- anh may bao (luu anh may bao va may cat)

PHÃ‚N TÃCH:
- Tá»« khÃ³a QUAN TRá»ŒNG: "may", "bao" (bá» "hinh/anh" vÃ¬ chá»‰ lÃ  loáº¡i)
- "may cat": CÃ³ "may" âœ“ nhÆ°ng KHÃ”NG cÃ³ "bao" âœ— â†’ LOáº I âŒ
- "áº£nh mÃ¡y bao": CÃ³ "may" âœ“ vÃ  "bao" âœ“ â†’ CHá»ŒN âœ…
- "anh may bao": CÃ³ "may" âœ“ vÃ  "bao" âœ“ â†’ CHá»ŒN âœ…

TRáº¢ Lá»œI:
áº£nh mÃ¡y bao
anh may bao

---

VÃ Dá»¤ 2:
Q: "hinh may cat"  
DS:
- áº£nh mÃ¡y cáº¯t 2 (luu anh may cat)
- áº£nh mÃ¡y bao (luu anh may bao va may cat)
- may cat (luu anh may bao va may cat)

PHÃ‚N TÃCH:
- Tá»« khÃ³a QUAN TRá»ŒNG: "may", "cat" (bá» "hinh/anh")
- "áº£nh mÃ¡y cáº¯t 2": CÃ³ "may" âœ“ vÃ  "cat/cáº¯t" âœ“ â†’ CHá»ŒN âœ…
- "áº£nh mÃ¡y bao": CÃ³ "may" âœ“ nhÆ°ng KHÃ”NG cÃ³ "cat" âœ— â†’ LOáº I âŒ
- "may cat": CÃ³ "may" âœ“ vÃ  "cat" âœ“ â†’ CHá»ŒN âœ…

TRáº¢ Lá»œI:
áº£nh mÃ¡y cáº¯t 2
may cat

---

VÃ Dá»¤ 3:
Q: "may bao"
DS:
- mÃ¡y bao (ghi chu abc)
- may cat (ghi chu xyz)
- áº£nh mÃ¡y bao (ghi chu 123)

PHÃ‚N TÃCH:
- Tá»« khÃ³a QUAN TRá»ŒNG: "may", "bao"
- "mÃ¡y bao": CÃ³ Cáº¢ 2 tá»« "may" âœ“ vÃ  "bao" âœ“ â†’ CHá»ŒN âœ…
- "may cat": CÃ³ "may" âœ“ nhÆ°ng KHÃ”NG cÃ³ "bao" âœ— â†’ LOáº I âŒ
- "áº£nh mÃ¡y bao": CÃ³ "may" âœ“ vÃ  "bao" âœ“ â†’ CHá»ŒN âœ…

TRáº¢ Lá»œI:
mÃ¡y bao
áº£nh mÃ¡y bao

---

ðŸ’¡ NGUYÃŠN Táº®C: Táº¤T Cáº¢ tá»« khÃ³a QUAN TRá»ŒNG (danh tá»« chÃ­nh) pháº£i cÃ³ trong TÃŠN FILE!

BÃ‚Y GIá»œ TRáº¢ Lá»œI (Má»–I TÃŠN Má»˜T DÃ’NG, hoáº·c "NONE" náº¿u khÃ´ng khá»›p):
"""
                        
                        try:
                            filter_resp = await llm.ainvoke(filter_prompt)
                            perf_times['gpt_filter'] = time.time() - filter_start
                            
                            matched_str = filter_resp.content.strip()
                            
                            if matched_str and matched_str != "NONE":
                                matched_names = [n.strip() for n in matched_str.split('\n') if n.strip() and n.strip() != "NONE"]
                                print(f"[hoi_thong_tin] B7: GPT chá»n {len(matched_names)} file (tÃ¬m theo TÃŠN): {matched_names[:3]}...")
                                
                                # Lá»c candidates theo tÃªn GPT chá»n (FUZZY MATCH)
                                def normalize_name(name):
                                    """Chuáº©n hÃ³a tÃªn: lowercase, bá» dáº¥u, bá» áº£nh/anh/hinh á»Ÿ Ä‘áº§u"""
                                    name = unidecode.unidecode(name.lower().strip())
                                    name = re.sub(r'^(anh|hinh)\s+', '', name)  # Bá» "anh/hinh" á»Ÿ Ä‘áº§u
                                    return name
                                
                                # Chuáº©n hÃ³a danh sÃ¡ch GPT chá»n
                                normalized_matched = {normalize_name(n) for n in matched_names}
                                
                                final_filtered_results = []
                                for item in candidates_for_llm_filter:
                                    norm_item_name = normalize_name(item['name'])
                                    # Kiá»ƒm tra exact match HOáº¶C contains
                                    if norm_item_name in normalized_matched or any(nm in norm_item_name for nm in normalized_matched):
                                        final_filtered_results.append(item)
                                        print(f"[DEBUG] âœ… Matched: '{item['name']}' (normalized: '{norm_item_name}')")
                                    else:
                                        print(f"[DEBUG] âŒ Skipped: '{item['name']}' (normalized: '{norm_item_name}')")
                            else:
                                print(f"[hoi_thong_tin] B7: GPT tráº£ vá» NONE, khÃ´ng tÃ¬m tháº¥y theo TÃŠN")
                                final_filtered_results = []
                        except Exception as e_gpt:
                            print(f"[hoi_thong_tin] B7: Lá»—i GPT filter: {e_gpt}, fallback hiá»ƒn thá»‹ táº¥t cáº£")
                            final_filtered_results = candidates_for_llm_filter
                    # --- ðŸš€ Káº¾T THÃšC GPT SEMANTIC FILTER ðŸš€ ---
                    
                    # AUTO-SEARCH IN NOTES náº¿u khÃ´ng tÃ¬m tháº¥y káº¿t quáº£ trong TÃŠN
                    if not final_filtered_results and not search_notes_mode:
                        print(f"[hoi_thong_tin] B7: KhÃ´ng tÃ¬m tháº¥y theo TÃŠN â†’ Tá»± Ä‘á»™ng tÃ¬m trong GHI CHÃš...")
                        await cl.Message(content=f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh theo TÃŠN vá»›i '{cau_hoi}'. Äang tá»± Ä‘á»™ng tÃ¬m trong **ghi chÃº**...").send()
                        
                        # Thay vÃ¬ gá»i Ä‘á»‡ quy, chuyá»ƒn sang cháº¿ Ä‘á»™ tÃ¬m trong ghi chÃº NGAY
                        search_notes_mode = True
                        
                        # Láº¥y danh sÃ¡ch files ÄÃƒ hiá»ƒn thá»‹ (trá»‘ng vÃ¬ khÃ´ng cÃ³ káº¿t quáº£ tá»« tÃªn)
                        already_shown_names = []
                        
                        # Chá»‰ láº¥y candidates chÆ°a Ä‘Æ°á»£c hiá»ƒn thá»‹ (táº¥t cáº£ vÃ¬ chÆ°a hiá»ƒn thá»‹ gÃ¬)
                        candidates_for_notes = candidates_for_llm_filter
                        
                        if not candidates_for_notes:
                            return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh nÃ o."
                        else:
                            file_list_str = "\n".join([f"- {item['name']} ({item['note']})" for item in candidates_for_notes])
                            
                            note_filter_prompt = f"""
Báº¡n lÃ  trá»£ lÃ½ tÃ¬m kiáº¿m file/áº£nh theo GHI CHÃš.

DANH SÃCH FILE/áº¢NH:
{file_list_str}

CÃ‚U Há»ŽI: "{cau_hoi}"

NHIá»†M Vá»¤:
TÃ¬m file/áº£nh cÃ³ GHI CHÃš (pháº§n trong ngoáº·c) khá»›p vá»›i cÃ¢u há»i.

QUY Táº®C:
1. CHá»ˆ so sÃ¡nh vá»›i GHI CHÃš (pháº§n trong ngoáº·c), Bá»Ž QUA TÃŠN FILE
2. Tráº£ vá» TÃŠN FILE (pháº§n trÆ°á»›c ngoáº·c) náº¿u ghi chÃº khá»›p
3. Náº¿u khÃ´ng khá»›p â†’ "NONE"

VÃ Dá»¤:
Q: "anh may bao"
DS: 
- áº£nh bá»™ dá»¥ng cá»¥ (luu anh bo dung cu va may bao)
- áº£nh gia Ä‘Ã¬nh (luu anh gia dinh)

â†’ áº£nh bá»™ dá»¥ng cá»¥
(vÃ¬ ghi chÃº cÃ³ "may bao", dÃ¹ TÃŠN FILE khÃ´ng cÃ³ "may bao")

TRáº¢ Lá»œI (CHá»ˆ TÃŠN hoáº·c NONE):
"""
                            try:
                                note_resp = await llm.ainvoke(note_filter_prompt)
                                note_matched_str = note_resp.content.strip()
                                
                                if note_matched_str and note_matched_str != "NONE":
                                    note_matched_names = [n.strip() for n in note_matched_str.split('\n') if n.strip() and n.strip() != "NONE"]
                                    print(f"[hoi_thong_tin] B7 (AUTO GHI CHÃš): GPT chá»n {len(note_matched_names)} file tá»« ghi chÃº: {note_matched_names}")
                                    
                                    final_filtered_results = [
                                        item for item in candidates_for_notes 
                                        if item['name'] in note_matched_names
                                    ]
                                else:
                                    print(f"[hoi_thong_tin] B7 (AUTO GHI CHÃš): KhÃ´ng tÃ¬m tháº¥y trong ghi chÃº")
                                    final_filtered_results = []
                            except Exception as e_note:
                                print(f"[hoi_thong_tin] B7 (AUTO GHI CHÃš): Lá»—i: {e_note}")
                                final_filtered_results = []
                        
                        # Náº¿u váº«n khÃ´ng tÃ¬m tháº¥y
                        if not final_filtered_results:
                            return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh nÃ o trong GHI CHÃš vá»›i '{cau_hoi}'."
                    elif not final_filtered_results and search_notes_mode:
                        return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh nÃ o trong GHI CHÃš vá»›i '{cau_hoi}'."
                    
                    # LÆ°u query Ä‘á»ƒ dÃ¹ng cho nÃºt "TÃ¬m thÃªm trong ghi chÃº"
                    has_note_search_button = len(final_filtered_results) > 0 and not is_view_all and not search_notes_mode
                    stored_query = cau_hoi
                    
                    # LÆ¯U DANH SÃCH FILE ÄÃƒ HIá»‚N THá»Š (Ä‘á»ƒ trÃ¡nh hiá»ƒn thá»‹ láº¡i khi tÃ¬m trong ghi chÃº)
                    if not search_notes_mode:
                        # Chá»‰ lÆ°u khi tÃ¬m theo TÃŠN (khÃ´ng lÆ°u khi tÃ¬m trong ghi chÃº)
                        shown_names = [item['name'] for item in final_filtered_results]
                        cl.user_session.set("last_search_results", shown_names)
                        print(f"[hoi_thong_tin] B7: LÆ°u {len(shown_names)} file Ä‘Ã£ hiá»ƒn thá»‹ Ä‘á»ƒ trÃ¡nh duplicate")
                    # --- ðŸš€ Káº¾T THÃšC FALLBACK ðŸš€ ---
                    
                    # V102: PhÃ¢n loáº¡i áº£nh theo fact_key vÃ  file
                    from collections import defaultdict
                    images_by_fact_key = defaultdict(list)
                    files = []
                    
                    # Hiá»ƒn thá»‹ header náº¿u káº¿t quáº£ tá»« tÃ¬m kiáº¿m ghi chÃº
                    if search_notes_mode:
                        await cl.Message(content="âœ… **Káº¿t quáº£ tá»« tÃ¬m kiáº¿m trong ghi chÃº:**").send()
                    
                    for item in final_filtered_results:
                        doc_id = item['id']; metadata = item['metadata']
                        content = metadata.get("original_content"); file_type = metadata.get("file_type", "file")
                        fact_key = metadata.get("fact_key", None)  # Láº¥y fact_key tá»« metadata
                        fact_label = metadata.get("fact_label", None)  # Láº¥y fact_label tiáº¿ng Viá»‡t tá»« metadata
                        
                        # Debug: In ra fact_key vÃ  fact_label Ä‘á»ƒ kiá»ƒm tra
                        print(f"[DEBUG] doc_id={doc_id}, fact_key={fact_key}, fact_label={fact_label}, file_type={file_type}")
                        
                        try:
                            path_match = re.search(r"path=([^|]+)", content)
                            name_match = re.search(r"name=([^|]+)", content)
                            note_match = re.search(r"note=([^|]+)", content)
                            if not path_match: continue
                            
                            full_path = path_match.group(1).strip()
                            saved_name = os.path.basename(full_path)
                            goc_name = name_match.group(1).strip() if name_match else "N/A"
                            goc_note = note_match.group(1).strip() if note_match else "(khÃ´ng ghi chÃº)"
                            
                            # Náº¿u khÃ´ng cÃ³ fact_key, dÃ¹ng tÃªn file lÃ m key
                            if not fact_key:
                                fact_key = goc_name
                            
                            if file_type == 'image':
                                # Group áº£nh theo fact_key
                                images_by_fact_key[fact_key].append({
                                    "doc_id": doc_id,
                                    "path": full_path,
                                    "name": goc_name,
                                    "note": goc_note,
                                    "saved_name": saved_name,
                                    "fact_key": fact_key,
                                    "fact_label": fact_label
                                })
                            else:
                                files.append({
                                    "doc_id": doc_id,
                                    "path": full_path,
                                    "name": goc_name,
                                    "note": goc_note,
                                    "file_type": file_type,
                                    "saved_name": saved_name
                                })
                        except Exception as e_parse:
                            print(f"[hoi_thong_tin] Lá»—i parse item: {e_parse}")
                            continue
                    
                    # V102: Hiá»ƒn thá»‹ má»—i fact_key thÃ nh 1 album riÃªng
                    print(f"[DEBUG] Tá»•ng sá»‘ fact_key groups: {len(images_by_fact_key)}")
                    print(f"[DEBUG] Tá»•ng sá»‘ files (khÃ´ng pháº£i áº£nh): {len(files)}")
                    
                    for fact_key, images_list in images_by_fact_key.items():
                        print(f"[DEBUG] fact_key='{fact_key}', sá»‘ áº£nh={len(images_list)}")
                        
                        if len(images_list) >= 2:
                            # Chuáº© bá»‹ dá»¯ liá»‡u cho ImageGrid
                            images_data = []
                            actions = []
                            for img in images_list:
                                # Skip náº¿u file khÃ´ng tá»“n táº¡i
                                if not os.path.exists(img['path']):
                                    print(f"[WARNING] âŒ File khÃ´ng tá»“n táº¡i, skip: {img['path']} (name={img['name']})")
                                    continue
                                else:
                                    print(f"[DEBUG] âœ… File tá»“n táº¡i: {img['path']}")
                                    
                                safe_href = f"/public/files/{img['saved_name']}"
                                images_data.append({
                                    "name": img['name'],
                                    "note": img['note'],
                                    "url": safe_href,
                                    "path": img['path'],
                                    "doc_id": img['doc_id'],
                                    "file_path": img['path']
                                })
                                
                                # Hidden action cho delete
                                actions.append(cl.Action(
                                    name="delete_file",
                                    value="delete",
                                    payload={"doc_id": img['doc_id'], "file_path": img['path']},
                                    label=f"DEL_{img['doc_id']}",
                                    description=f"Delete {img['name']}"
                                ))
                            
                            # TÃªn album: DÃ¹ng fact_label tá»« metadata (tiáº¿ng Viá»‡t cÃ³ dáº¥u)
                            # Láº¥y fact_label tá»« áº£nh Ä‘áº§u tiÃªn trong group (vÃ¬ táº¥t cáº£ áº£nh cÃ¹ng fact_key Ä‘á»u cÃ³ cÃ¹ng fact_label)
                            display_label = images_list[0].get('fact_label')
                            if not display_label:
                                # Fallback náº¿u khÃ´ng cÃ³ fact_label trong metadata
                                if fact_key == images_list[0]['name']:
                                    display_label = fact_key  # DÃ¹ng tÃªn file gá»‘c
                                else:
                                    display_label = fact_key.replace("_", " ").title()
                            
                            # Äáº¿m sá»‘ áº£nh THá»°C Táº¾ sau khi lá»c file khÃ´ng tá»“n táº¡i
                            actual_count = len(images_data)
                            print(f"[DEBUG] Hiá»ƒn thá»‹ album: '{display_label}' vá»›i {actual_count} áº£nh (gá»‘c: {len(images_list)})")
                            
                            # Chá»‰ hiá»ƒn thá»‹ náº¿u cÃ²n áº£nh
                            if actual_count == 0:
                                print(f"[WARNING] Album '{display_label}' khÃ´ng cÃ²n áº£nh nÃ o tá»“n táº¡i, skip!")
                                continue
                            elif actual_count == 1:
                                # Chá»‰ 1 áº£nh â†’ hiá»ƒn thá»‹ Ä‘Æ¡n láº»
                                el = cl.CustomElement(
                                    name="ImageGrid",
                                    props={"title": f"ðŸ“¸ {display_label} (1 áº£nh)", "images": images_data},
                                    display="inline",
                                )
                                await cl.Message(content="", elements=[el]).send()
                            else:
                                # Nhiá»u áº£nh â†’ hiá»ƒn thá»‹ album
                                el = cl.CustomElement(
                                    name="ImageGrid",
                                    props={"title": f"ðŸ“¸ {display_label} ({actual_count} áº£nh)", "images": images_data},
                                    display="inline",
                                )
                                await cl.Message(content="", elements=[el]).send()
                            
                            # âŒ KHÃ”NG Gá»¬I actions riÃªng - ImageGrid Ä‘Ã£ cÃ³ nÃºt Táº£i/XÃ³a rá»“i!
                        elif len(images_list) == 1:
                            # 1 áº£nh: DÃ¹ng ImageGrid luÃ´n (thá»‘ng nháº¥t UI)
                            img = images_list[0]
                            
                            # Skip náº¿u file khÃ´ng tá»“n táº¡i
                            if not os.path.exists(img['path']):
                                print(f"[WARNING] âŒ File (Ä‘Æ¡n) khÃ´ng tá»“n táº¡i, skip: {img['path']} (name={img['name']})")
                                continue
                            else:
                                print(f"[DEBUG] âœ… File (Ä‘Æ¡n) tá»“n táº¡i: {img['path']}")
                            
                            # Láº¥y fact_label tá»« áº£nh
                            single_label = img.get('fact_label')
                            if not single_label:
                                if fact_key == img['name']:
                                    single_label = fact_key
                                else:
                                    single_label = fact_key.replace("_", " ").title()
                            
                            images_data = [{
                                "name": img['name'],
                                "note": img['note'],
                                "url": f"/public/files/{img['saved_name']}",
                                "path": img['path'],
                                "file_path": img['path'],
                                "doc_id": img['doc_id']
                            }]
                            el = cl.CustomElement(
                                name="ImageGrid",
                                props={"title": f"ðŸ“¸ {single_label} (1 áº£nh)", "images": images_data},
                                display="inline",
                            )
                            await cl.Message(content="", elements=[el]).send()
                    
                    # Hiá»ƒn thá»‹ files (náº¿u cÃ³) - DÃ¹ng FileGrid
                    if files:
                        files_data = []
                        for f in files:
                            files_data.append({
                                "name": f['name'],
                                "note": f['note'],
                                "type": f.get('file_type', 'FILE').upper(),
                                "url": f"/public/files/{f['saved_name']}",
                                "file_path": f['path'],
                                "doc_id": f['doc_id']
                            })
                        
                        el = cl.CustomElement(
                            name="FileGrid",
                            props={"title": f"ðŸ“ TÃ i liá»‡u ({len(files)})", "files": files_data},
                            display="inline",
                        )
                        await cl.Message(content="", elements=[el]).send()
                    
                    # âœ¨ NÃšT TÃŒM THÃŠM TRONG GHI CHÃš âœ¨
                    if has_note_search_button:
                        note_search_action = cl.Action(
                            name="search_in_notes",
                            payload={"query": stored_query, "search_notes": True},
                            label="ðŸ” TÃ¬m thÃªm trong ghi chÃº",
                            description="TÃ¬m kiáº¿m file/áº£nh cÃ³ ghi chÃº khá»›p vá»›i cÃ¢u há»i"
                        )
                        await cl.Message(content="ðŸ’¡ Náº¿u muá»‘n tÃ¬m thÃªm trong **ghi chÃº**, nháº¥n nÃºt bÃªn dÆ°á»›i:", actions=[note_search_action]).send()
                    
                    # Return rá»—ng Ä‘á»ƒ Agent khÃ´ng hiá»ƒn thá»‹ thÃªm message
                    return ""
                
                else: 
                    print(f"[hoi_thong_tin] B7 (Sá»­a lá»—i V93): Gá»­i {len(final_results_to_display)} context (ÄÃƒ Sáº®P Xáº¾P) cho RAG Q&A (Prompt V93)...")
                    
                    final_context_list = [content for _, content, _ in final_results_to_display if content]
                    context_tho = "\n---\n".join(final_context_list)
                    if not context_tho.strip(): return "â„¹ï¸ ÄÃ£ lá»c, nhÆ°ng ná»™i dung cá»§a chÃºng bá»‹ rá»—ng."
                    
                    print(f"[hoi_thong_tin] B8: Gá»­i context ({len(context_tho)} chars) cho LLM Ä‘á»ƒ TRáº¢ Lá»œI...")
                    
                    # --- ðŸš€ ÄO LÆ¯á»œNG LLM ANSWER ðŸš€ ---
                    llm_answer_start = time.time()
                    
                    custom_prompt = f"""
                    Báº¡n lÃ  má»™t trá»£ lÃ½ thÃ´ng tin Cá»°C Ká»² THÃ”NG MINH. Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  tráº£ lá»i cÃ¢u há»i cá»§a ngÆ°á»i dÃ¹ng (Input) dá»±a trÃªn (Context).

                    Context:
                    {context_tho}
                    
                    Input: {cau_hoi}

                    QUY Táº®C PHÃ‚N TÃCH (Ráº¤T QUAN TRá»ŒNG):
                    1. Context Ä‘Ã£ Ä‘Æ°á»£c Sáº®P Xáº¾P THEO THá»œI GIAN. 
                    ThÃ´ng tin Má»šI NHáº¤T náº±m á»Ÿ TRÃŠN CÃ™NG (Äáº§u tiÃªn).
                    2. Náº¿u Context chá»©a thÃ´ng tin MÃ‚U THUáºªN (vÃ­ dá»¥: "tÃ´i thÃ­ch Äƒn phá»Ÿ" VÃ€ "tÃ´i thÃ­ch Äƒn bÃºn bÃ²"), 
                    hÃ£y Æ¯U TIÃŠN TUYá»†T Äá»I thÃ´ng tin Ä‘áº§u tiÃªn (má»›i nháº¥t).
                    3. Chá»‰ tráº£ lá»i dá»±a trÃªn thÃ´ng tin Má»šI NHáº¤T (Äáº§u tiÃªn) náº¿u cÃ³ mÃ¢u thuáº«n.
                    4. Náº¿u context khÃ´ng cÃ³ thÃ´ng tin, hÃ£y nÃ³i "TÃ´i khÃ´ng tÃ¬m tháº¥y thÃ´ng tin nÃ y trong context."
                    
                    5. âš ï¸ Äáº¶C BIá»†T QUAN TRá»ŒNG - KHI CÃ“ IP/HOSTNAME/ID Cá»¤ THá»‚:
                       - Náº¿u Input há»i vá» "10.1.2.15" â†’ CHá»ˆ tráº£ lá»i thÃ´ng tin ÄÃšNG vá» 10.1.2.15
                       - KHÃ”NG láº¥y nháº§m thÃ´ng tin cá»§a 10.1.2.200 hay IP khÃ¡c
                       - Náº¿u Context cÃ³ NHIá»€U IP cÃ¹ng lÃºc â†’ TÃŒM pháº§n liÃªn quan CHÃNH XÃC vá»›i IP trong Input
                       - Náº¿u Context KHÃ”NG CÃ“ thÃ´ng tin cá»¥ thá»ƒ vá» IP Ä‘Ã³ â†’ NÃ³i "KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin vá» [IP] trong context"
                    
                    VÃ­ dá»¥:
                    Context:
                    ```
                    10.1.2.15, 10.1.2.16
                    user: root
                    pass: CaoHung@2019esx
                    ---
                    Link: https://10.1.2.200
                    user: administrator@caohung.local
                    pass: P@ssw0rd!@#2504.
                    ```
                    
                    Input: "user pass cá»§a 10.1.2.15"
                    CÃ¢u tráº£ lá»i ÄÃšNG: user: root, pass: CaoHung@2019esx
                    
                    Input: "user pass cá»§a 10.1.2.200"
                    CÃ¢u tráº£ lá»i ÄÃšNG: user: administrator@caohung.local, pass: P@ssw0rd!@#2504.

                    VÃ­ dá»¥ Context (ÄÃ£ sáº¯p xáº¿p):
                    tÃ´i CHá»ˆ thÃ­ch Äƒn phá»Ÿ
                    ---
                    tÃ´i thÃ­ch Äƒn bÃºn bÃ²
                    ---
                    tÃ´i thÃ­ch Äƒn cÆ¡m
                    
                    Input: tÃ´i thÃ­ch Äƒn gÃ¬?
                    CÃ¢u tráº£ lá»i (ÄÃšNG): Báº¡n CHá»ˆ thÃ­ch Äƒn phá»Ÿ.
                    
                    Input: {cau_hoi}
                    CÃ¢u tráº£ lá»i (dá»±a trÃªn thÃ´ng tin Má»šI NHáº¤T vÃ  CHÃNH XÃC vá»›i Input):
                    """
                    
                    resp = await llm.ainvoke(custom_prompt)
                    perf_times['llm_answer'] = time.time() - llm_answer_start
                    llm_answer = resp.content.strip()
                    
                    if not llm_answer or "khÃ´ng cÃ³ thÃ´ng tin" in llm_answer.lower() or "khÃ´ng tÃ¬m tháº¥y" in llm_answer.lower():
                        print(f"LLM RAG Q&A (V93) tráº£ vá» khÃ´ng cÃ³ gÃ¬: {llm_answer}")
                        
                        # --- ðŸš€ FALLBACK: GPT FILENAME MATCHING ðŸš€ ---
                        # Náº¿u LLM khÃ´ng tÃ¬m tháº¥y â†’ láº¥y Táº¤T Cáº¢ tÃªn file, gá»­i GPT lá»c
                        print("[hoi_thong_tin] FALLBACK: Láº¥y táº¥t cáº£ tÃªn file, gá»­i GPT lá»c...")
                        
                        if file_type_filter:
                            # TÃ¬m trong ChromaDB vá»›i filter file_type
                            try:
                                all_files_results = vectorstore.get(
                                    where={
                                        "$and": [
                                            {"user_id": user_id_str},
                                            file_type_filter
                                        ]
                                    },
                                    include=["metadatas"]
                                )
                                
                                # Láº¥y Táº¤T Cáº¢ tÃªn file
                                all_file_names = []
                                file_map = {}  # doc_id -> metadata
                                
                                for doc_id, metadata in zip(all_files_results['ids'], all_files_results['metadatas']):
                                    if not metadata:
                                        continue
                                    
                                    original_content = metadata.get("original_content", "")
                                    name_match = re.search(r"name=([^|]+)", original_content)
                                    note_match = re.search(r"note=([^|]+)", original_content)
                                    
                                    if not name_match:
                                        continue
                                    
                                    file_name = name_match.group(1).strip()
                                    file_note = note_match.group(1).strip() if note_match else ""
                                    
                                    all_file_names.append(f"- {file_name} ({file_note})")
                                    file_map[file_name] = {
                                        "doc_id": doc_id,
                                        "metadata": metadata,
                                        "note": file_note
                                    }
                                
                                if all_file_names:
                                    print(f"[FALLBACK GPT] CÃ³ {len(all_file_names)} file, gá»­i GPT lá»c...")
                                    
                                    # Gá»i GPT Ä‘á»ƒ lá»c
                                    filter_prompt = f"""
Báº¡n lÃ  trá»£ lÃ½ tÃ¬m kiáº¿m file/áº£nh THÃ”NG MINH.

DANH SÃCH FILE/áº¢NH:
{chr(10).join(all_file_names)}

CÃ‚U Há»ŽI Cá»¦A USER: "{cau_hoi}"

NHIá»†M Vá»¤:
HÃ£y TÃŒM vÃ  LIá»†T KÃŠ Táº¤T Cáº¢ tÃªn file/áº£nh KHá»šP vá»›i cÃ¢u há»i cá»§a user.

QUY Táº®C:
1. Hiá»ƒu NGá»® Cáº¢NH cá»§a cÃ¢u há»i (vÃ­ dá»¥: "hÃ  ná»™i" khá»›p vá»›i "du lá»‹ch hÃ  ná»™i", "áº£nh hÃ  ná»™i")
2. CHá»ˆ tráº£ vá» tÃªn file CHÃNH XÃC tá»« danh sÃ¡ch trÃªn (giá»¯ nguyÃªn dáº¥u tiáº¿ng Viá»‡t)
3. Náº¿u KHÃ”NG tÃ¬m tháº¥y file nÃ o khá»›p â†’ tráº£ vá» "NONE"
4. Náº¿u tÃ¬m tháº¥y â†’ tráº£ vá» DANH SÃCH tÃªn file, má»—i tÃªn 1 dÃ²ng, KHÃ”NG thÃªm dáº¥u "-" hay sá»‘ thá»© tá»±

VÃ Dá»¤:
Input: "cho toi anh ha noi"
Danh sÃ¡ch cÃ³: "áº£nh du lá»‹ch hÃ  ná»™i", "áº£nh Ä‘i chÆ¡i gia Ä‘Ã¬nh"
Output:
áº£nh du lá»‹ch hÃ  ná»™i

Input: "anh di ha noi"
Danh sÃ¡ch cÃ³: "áº£nh du lá»‹ch hÃ  ná»™i", "áº£nh cÃ¡ nhÃ¢n"
Output:
NONE
(vÃ¬ "Ä‘i hÃ  ná»™i" â‰  "du lá»‹ch hÃ  ná»™i", ngá»¯ cáº£nh khÃ¡c)

BÃ‚Y GIá»œ HÃƒY TRáº¢ Lá»œI (CHá»ˆ TÃŠN FILE hoáº·c NONE):
"""
                                    
                                    filter_resp = await llm.ainvoke(filter_prompt)
                                    matched_names_str = filter_resp.content.strip()
                                    
                                    if matched_names_str and matched_names_str != "NONE":
                                        # Parse tÃªn file tá»« response
                                        matched_names = [line.strip() for line in matched_names_str.split('\n') if line.strip()]
                                        
                                        print(f"[FALLBACK GPT] GPT chá»n {len(matched_names)} file: {matched_names}")
                                        
                                        # Láº¥y metadata cá»§a file Ä‘Æ°á»£c chá»n
                                        final_filtered_results = []
                                        for name in matched_names:
                                            if name in file_map:
                                                file_info = file_map[name]
                                                final_filtered_results.append({
                                                    "id": file_info["doc_id"],
                                                    "name": name,
                                                    "note": file_info["note"],
                                                    "metadata": file_info["metadata"]
                                                })
                                        
                                        if final_filtered_results:
                                            # Hiá»ƒn thá»‹ (dÃ¹ng láº¡i code hiá»ƒn thá»‹ tá»« B7)
                                            images = []
                                            files = []
                                            images_by_fact_key = defaultdict(list)
                                            
                                            for item in final_filtered_results:
                                                doc_id = item["id"]
                                                goc_name = item["name"]
                                                goc_note = item["note"]
                                                metadata = item["metadata"]
                                                
                                                file_type = metadata.get("file_type", "text")
                                                saved_name = metadata.get("saved_name", "")
                                                fact_key = metadata.get("fact_key", "general")
                                                fact_label = metadata.get("fact_label", fact_key.replace("_", " ").title())
                                                
                                                full_path = os.path.join(PUBLIC_FILES_DIR, saved_name)
                                                
                                                if file_type == "image":
                                                    images_by_fact_key[fact_key].append({
                                                        "doc_id": doc_id,
                                                        "path": full_path,
                                                        "name": goc_name,
                                                        "note": goc_note,
                                                        "saved_name": saved_name,
                                                        "fact_key": fact_key,
                                                        "fact_label": fact_label
                                                })
                                            
                                            # Hiá»ƒn thá»‹ áº£nh theo album
                                            for fact_key, images_list in images_by_fact_key.items():
                                                if len(images_list) >= 2:
                                                    images_data = []
                                                    for img in images_list:
                                                        if not os.path.exists(img['path']):
                                                            continue
                                                        safe_href = f"/public/files/{img['saved_name']}"
                                                        images_data.append({
                                                            "name": img['name'],
                                                            "note": img['note'],
                                                            "url": safe_href,
                                                            "path": img['path'],
                                                            "doc_id": img['doc_id'],
                                                            "file_path": img['path']
                                                        })
                                                    
                                                    if images_data:
                                                        fact_label = images_list[0]['fact_label']
                                                        await cl.Message(
                                                            content=f"ðŸ“ **{fact_label}** ({len(images_data)} áº£nh - GPT lá»c)",
                                                            elements=[
                                                                cl.CustomElement(
                                                                    name="ImageGrid",
                                                                    props={"title": fact_label, "images": images_data}
                                                                )
                                                            ]
                                                        ).send()
                                            
                                            return f"âœ… ÄÃ£ tÃ¬m tháº¥y {len(final_filtered_results)} file/áº£nh khá»›p vá»›i '{cau_hoi}' (GPT lá»c theo tÃªn file)"
                                    else:
                                        print("[FALLBACK GPT] GPT tráº£ vá» NONE, khÃ´ng tÃ¬m tháº¥y file khá»›p")
                                else:
                                    print("[FALLBACK GPT] KhÃ´ng cÃ³ file nÃ o trong DB")
                            except Exception as e_fallback:
                                print(f"[FALLBACK GPT] Lá»—i: {e_fallback}")
                                import traceback
                                traceback.print_exc()
                        
                        # Náº¿u váº«n khÃ´ng tÃ¬m tháº¥y
                        return f"â„¹ï¸ TÃ´i tÃ¬m tháº¥y {len(final_results_to_display)} má»¥c liÃªn quan, nhÆ°ng khÃ´ng tÃ¬m tháº¥y cÃ¢u tráº£ lá»i chÃ­nh xÃ¡c cho '{cau_hoi}' trong Ä‘Ã³."
                    else:
                        return llm_answer
                    
        except Exception as e:
            import traceback; traceback.print_exc()
            return f"âŒ Lá»—i RAG (Sá»­a lá»—i V96): {e}"
        finally:
            # --- ðŸš€ PERFORMANCE SUMMARY (V104) ðŸš€ ---
            total_time = time.time() - perf_start
            
            # TÃ­nh thá»i gian cÃ¡c bÆ°á»›c
            classify_time = perf_times.get('classify', 0)
            embed_time = perf_times.get('embeddings', 0)
            chroma_time = perf_times.get('chroma', 0)
            sentence_window_time = perf_times.get('sentence_window', 0)
            sort_time = perf_times.get('sorting', 0)
            filter_time = perf_times.get('gpt_filter', 0)
            llm_answer_time = perf_times.get('llm_answer', 0)
            
            # V111: Náº¿u cháº¡y song song, classify_time Ä‘Ã£ bao gá»“m embed_time
            parallel_note = ""
            if classify_time > 0 and embed_time == 0:
                parallel_note = " (bao gá»“m Embeddings âš¡)"
            
            # Log summary
            print(f"\n{'='*60}")
            print(f"[PERFORMANCE V111] Query: '{cau_hoi[:50]}'")
            print(f"{'='*60}")
            print(f"  GPT Classify:      {classify_time:.3f}s {'(SKIPPED âš¡)' if classify_time == 0 else parallel_note}")
            print(f"  OpenAI Embeddings: {embed_time:.3f}s {'(Song song âš¡)' if embed_time == 0 and classify_time > 0 else ''}")
            print(f"  ChromaDB Search:   {chroma_time:.3f}s")
            print(f"  Sentence Window:   {sentence_window_time:.3f}s")
            print(f"  Sorting Results:   {sort_time:.3f}s")
            print(f"  GPT Filter:        {filter_time:.3f}s")
            print(f"  LLM Answer:        {llm_answer_time:.3f}s {'(SKIPPED âš¡)' if llm_answer_time == 0 else ''}")
            print(f"  {'â”€'*58}")
            print(f"  TOTAL TIME:        {total_time:.3f}s")
            print(f"{'='*60}\n")
    
    @tool
    async def xem_lich_nhac() -> str:
        """
        Hiá»ƒn thá»‹ táº¥t cáº£ cÃ¡c lá»‹ch nháº¯c (reminders)
        Ä‘ang hoáº¡t Ä‘á»™ng trong UI.
        """
        try: await ui_show_active_reminders()
        except Exception as e: return f"âŒ Lá»—i khi hiá»ƒn thá»‹ lá»‹ch: {e}"
        return "âœ… ÄÃ£ liá»‡t kÃª cÃ¡c lá»‹ch nháº¯c Ä‘ang hoáº¡t Ä‘á»™ng."
 
    @tool("tim_kiem_file")
    async def tim_kiem_file(tu_khoa: str):
        """
        ðŸ” TÃŒM KIáº¾M file/áº£nh theo TÃŠN Cá»¤ THá»‚ (exact name match).
        
        âœ… DÃ™NG KHI user muá»‘n TÃŒM file cÃ³ TÃŠN CHÃNH XÃC:
        - "cho tÃ´i file cÃ³ tÃªn 2022" â†’ tu_khoa = "2022"
        - "cho tÃ´i file ds 2022" â†’ tu_khoa = "ds 2022"  
        - "file bÃ¡o cÃ¡o thÃ¡ng 5" â†’ tu_khoa = "bÃ¡o cÃ¡o thÃ¡ng 5"
        - "tÃ¬m file tÃªn lÃ  xyz" â†’ tu_khoa = "xyz"
        
        âŒ KHÃ”NG DÃ™NG khi:
        - User há»i vá» CHá»¦ Äá»€/Ná»˜I DUNG (dÃ¹ng hoi_thong_tin): "hÃ¬nh vá» du lá»‹ch", "áº£nh thuá»™c danh má»¥c du lá»‹ch"
        - User muá»‘n xem Táº¤T Cáº¢ file (dÃ¹ng xem_danh_sach_file)
        
        Tráº£ vá» file/áº£nh cÃ³ TÃŠN khá»›p nháº¥t (cÃ³ LLM smart filter).
        """
        vectorstore = cl.user_session.get("vectorstore")
        llm = cl.user_session.get("llm_logic")
        if not vectorstore: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore."
        if not llm: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y LLM."
        
        try:
            # B1. TÃŒM báº±ng Python filter (dÃ¹ng hÃ m cÃ³ sáºµn)
            candidates = await asyncio.to_thread(
                _find_files_by_name_db, vectorstore, tu_khoa
            )
            
            if not candidates:
                return f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh nÃ o khá»›p vá»›i '{tu_khoa}'."
            
            # B2. Náº¿u cÃ³ NHIá»€U káº¿t quáº£ â†’ LLM lá»c chá»n 1
            if len(candidates) > 1:
                print(f"[tim_kiem_file] TÃ¬m tháº¥y {len(candidates)} candidates, dÃ¹ng LLM chá»n best match...")
                
                list_str = "\n".join([
                    f"{i+1}. {c.get('original_name', 'Unknown')} (timestamp: {c.get('timestamp', 'N/A')})"
                    for i, c in enumerate(candidates[:10])  # Chá»‰ show 10 Ä‘áº§u
                ])
                
                filter_prompt = f"""User tÃ¬m kiáº¿m: "{tu_khoa}"

Danh sÃ¡ch file tÃ¬m tháº¥y:
{list_str}

Chá»n file KHá»šP NHáº¤T (tráº£ vá» sá»‘ thá»© tá»± 1-{min(len(candidates), 10)}). 
Náº¿u khÃ´ng cháº¯c cháº¯n, chá»n file CÃ“ NÄ‚M/NGÃ€Y khá»›p hoáº·c tÃªn gáº§n giá»‘ng nháº¥t.
Chá»‰ tráº£ vá» 1 sá»‘, khÃ´ng giáº£i thÃ­ch."""

                resp = await llm.ainvoke(filter_prompt)
                choice_text = resp.content.strip()
                
                try:
                    choice_idx = int(choice_text) - 1
                    if 0 <= choice_idx < len(candidates):
                        best_match = candidates[choice_idx]
                        print(f"[tim_kiem_file] LLM chá»n #{choice_idx+1}: {best_match.get('original_name')}")
                    else:
                        print(f"[tim_kiem_file] LLM tráº£ vá» index ngoÃ i range, láº¥y Ä‘áº§u tiÃªn")
                        best_match = candidates[0]
                except:
                    print(f"[tim_kiem_file] LLM khÃ´ng tráº£ vá» sá»‘, láº¥y Ä‘áº§u tiÃªn")
                    best_match = candidates[0]
            else:
                best_match = candidates[0]
            
            # B3. Tráº£ vá» link/áº£nh
            saved_path = best_match.get("file_path", "")
            original_name = best_match.get("original_name", tu_khoa)
            is_image = best_match.get("type") == "[IMAGE]"
            
            if not saved_path:
                return f"âŒ KhÃ´ng tÃ¬m tháº¥y Ä‘Æ°á»ng dáº«n file cho '{original_name}'."
            
            # V100: FIX - Náº¿u file thiáº¿u extension, copy sang tÃªn má»›i
            orig_ext = os.path.splitext(original_name)[1]
            if orig_ext and not saved_path.endswith(orig_ext):
                # File hiá»‡n táº¡i thiáº¿u extension â†’ Copy sang file má»›i
                saved_path_with_ext = saved_path + orig_ext
                
                if os.path.isfile(saved_path) and not os.path.exists(saved_path_with_ext):
                    try:
                        import shutil
                        shutil.copy2(saved_path, saved_path_with_ext)
                        print(f"[tim_kiem_file] V100: ÄÃ£ copy file sang tÃªn cÃ³ extension: {saved_path_with_ext}")
                        saved_path = saved_path_with_ext
                    except Exception as e:
                        print(f"[tim_kiem_file] V100: Lá»—i khi copy file: {e}")
                elif os.path.exists(saved_path_with_ext):
                    # File cÃ³ extension Ä‘Ã£ tá»“n táº¡i
                    saved_path = saved_path_with_ext
            
            # DEBUG: Log path Ä‘á»ƒ kiá»ƒm tra
            print(f"[tim_kiem_file] DEBUG: saved_path='{saved_path}'")
            print(f"[tim_kiem_file] DEBUG: os.path.isfile()={os.path.isfile(saved_path) if saved_path else False}")
            
            if not os.path.isfile(saved_path):
                return f"âŒ File '{original_name}' khÃ´ng tá»“n táº¡i (path: {saved_path})."
            
            # V100: DÃ¹ng Chainlit Element thay vÃ¬ Markdown link Ä‘á»ƒ trÃ¡nh ZIP
            try:
                # Táº¡o Chainlit File element vá»›i tÃªn file gá»‘c
                file_element = cl.File(
                    name=original_name,  # TÃªn file gá»‘c (cÃ³ extension)
                    path=saved_path,     # Path Ä‘áº§y Ä‘á»§
                    display="inline"     # Hiá»ƒn thá»‹ inline
                )
                
                # Gá»­i file element
                await cl.Message(
                    content=f"TÃ¬m tháº¥y file: **{original_name}**",
                    elements=[file_element]
                ).send()
                
                # Return rá»—ng Ä‘á»ƒ Agent khÃ´ng hiá»ƒn thá»‹ thÃªm message
                return ""
                
            except Exception as e:
                # Fallback: DÃ¹ng URL cÅ© náº¿u Element lá»—i
                print(f"[tim_kiem_file] Lá»—i táº¡o File element: {e}")
                saved_name = os.path.basename(saved_path)
                file_url = f"/public/files/{saved_name}"
                safe_name = html.escape(original_name)
                
                if is_image:
                    return f"TÃ¬m tháº¥y áº£nh: \n![{safe_name}]({file_url})"
                else:
                    return f"TÃ¬m tháº¥y file: **[{safe_name}]({file_url})**"
                
        except Exception as e:
            import traceback; traceback.print_exc()
            return f"âŒ Lá»—i khi tÃ¬m file (V98): {e}"

    # (THAY THáº¾ CLASS NÃ€Y - khoáº£ng dÃ²ng 3515)
    class XoaFileSchema(BaseModel):
        noi_dung_can_xoa: str = Field(..., description="Ná»™i dung hoáº·c tÃªn cá»§a file/áº£nh (Ä‘á»ƒ XÃ“A)")

    # (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 3521)
    @tool("xoa_file_da_luu", args_schema=XoaFileSchema)
    async def xoa_file_da_luu(noi_dung_can_xoa: str) -> str:
        """
        (Sá»¬A) TÃ¬m vÃ  HIá»‚N THá»Š Táº¤T Cáº¢ file/áº£nh Ä‘Ã£ lÆ°u khá»›p
        vá»›i nÃºt xÃ³a riÃªng cho tá»«ng má»¥c (giá»‘ng xoa_ghi_chu).
        (Sá»¬A: Hiá»ƒn thá»‹ preview áº£nh náº¿u lÃ  [IMAGE])
        """
        vectorstore = cl.user_session.get("vectorstore")
        if not vectorstore: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore."

        # B1. TÃŒM (DÃ¹ng hÃ m Python + unidecode)
        # --- ðŸš€ Sá»¬A: DÃ¹ng biáº¿n má»›i ðŸš€ ---
        files_found = await asyncio.to_thread(
            _find_files_by_name_db, vectorstore, noi_dung_can_xoa
        )
        
        if not files_found:
            # --- ðŸš€ Sá»¬A: DÃ¹ng biáº¿n má»›i ðŸš€ ---
            return f"â„¹ï¸ KhÃ´ng tÃ¬m tháº¥y file/áº£nh nÃ o khá»›p vá»›i '{noi_dung_can_xoa}'."
            
        # B2. HIá»‚N THá»Š (Gá»­i tin nháº¯n thÃ´ng bÃ¡o)
        await cl.Message(
            # --- ðŸš€ Sá»¬A: DÃ¹ng biáº¿n má»›i ðŸš€ ---
            content=f"âœ… TÃ´i tÃ¬m tháº¥y {len(files_found)} file/áº£nh khá»›p vá»›i '{noi_dung_can_xoa}':"
        ).send()
        
        # --- ðŸš€ Káº¾T THÃšC Sá»¬A ðŸš€ ---
        
        # B3. Láº¶P VÃ€ Gá»¬I Tá»ªNG Má»¤C (Code bÃªn dÆ°á»›i giá»¯ nguyÃªn)
        for item in files_found:
            doc_id = item['doc_id']
            file_path = item['file_path']
            content = item['original_name']
            
            # 3a. (Má»šI) Chuáº©n bá»‹ hiá»ƒn thá»‹ (Markdown)
            safe_href = f"/public/files/{item['saved_name']}"
            safe_name = html.escape(content)
            display_content = ""

            if item['type'] == '[IMAGE]':
                # (Má»šI) Hiá»ƒn thá»‹ TÃŠN + áº¢NH
                display_content = f"**{safe_name}** [IMAGE]\n![{safe_name}]({safe_href})"
            else:
                # (CÅ¨) Chá»‰ hiá»ƒn thá»‹ TÃŠN
                display_content = f"**{safe_name}** [FILE]"

            # 3b. Táº¡o tin nháº¯n (chÆ°a gá»­i)
            # (Sá»¬A) DÃ¹ng display_content
            msg = cl.Message(
                content=f"{display_content}\nâ€¢ Ghi chÃº: *{item['note']}*"
            )
            
            # 3c. Táº¡o nÃºt XÃ³a (Trá» vá» callback 'delete_file' Ä‘Ã£ cÃ³)
            actions = [
                cl.Action(
                    name="delete_file", # <-- Gá»i callback 'delete_file' Ä‘Ã£ cÃ³
                    payload={"doc_id": doc_id, "file_path": file_path, "message_id": msg.id},
                    label="ðŸ—‘ï¸ XÃ³a file nÃ y"
                )
            ]
            
            # 3d. GÃ¡n action vÃ  gá»­i
            msg.actions = actions
            await msg.send()
            
        # B4. Tráº£ vá» thÃ´ng bÃ¡o cho Agent
        return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(files_found)} káº¿t quáº£ khá»›p vá»›i cÃ¡c nÃºt xÃ³a."
    
    
    @tool("xem_danh_sach_file")
    async def xem_danh_sach_file() -> str:
        """
        âš ï¸ QUAN TRá»ŒNG: CHá»ˆ dÃ¹ng khi user muá»‘n xem Táº¤T Cáº¢ file KHÃ”NG Lá»ŒC.
        
        Sá»¬ Dá»¤NG KHI:
        - "xem táº¥t cáº£ file"
        - "show all files/images"
        - "danh sÃ¡ch Ä‘áº§y Ä‘á»§"
        
        âŒ KHÃ”NG DÃ™NG KHI:
        - CÃ³ Báº¤T Ká»² tá»« khÃ³a lá»c nÃ o (nÄƒm, tÃªn, chá»§ Ä‘á»): "file 2022", "áº£nh du lá»‹ch", "ds 2022"
        - User muá»‘n TÃŒM file cá»¥ thá»ƒ â†’ DÃ¹ng `tim_kiem_file` thay tháº¿
        """
        try: await ui_show_active_files()
        except Exception as e: return f"âŒ Lá»—i khi hiá»ƒn thá»‹ danh sÃ¡ch file: {e}"
        return "âœ… ÄÃ£ liá»‡t kÃª danh sÃ¡ch file."

    @tool(args_schema=PushThuSchema)
    def push_thu(noidung: str):
        """
        (DEBUG) Gá»­i má»™t thÃ´ng bÃ¡o push (thÃ´ng bÃ¡o)
        thá»­ nghiá»‡m ngay láº­p tá»©c.
        """
        try:
            internal_session_id = cl.user_session.get("chainlit_internal_id")
            if not internal_session_id: return "âŒ Lá»–I: KhÃ´ng tÃ¬m tháº¥y 'chainlit_internal_id' (F5)."
            clean_text = (noidung or "").strip()
            _do_push(internal_session_id, clean_text or "Test push")
            return f"PUSH_THU_OK ({clean_text})"
        except Exception as e: return f"PUSH_THU_ERROR: {e}"

    # --- ðŸš€ Báº®T Äáº¦U Cáº¬P NHáº¬T LOGIC TOOL (dÃ²ng 2060) ðŸš€ ---
    # (THAY THáº¾ CLASS NÃ€Y - khoáº£ng dÃ²ng 4316)
    class DatLichCongViecSchema(BaseModel):
        noi_dung: str = Field(..., description="Ná»™i dung cÃ´ng viá»‡c, vÃ­ dá»¥: 'HoÃ n thÃ nh bÃ¡o cÃ¡o'")
        thoi_gian: str = Field(..., description="Thá»i gian Ä‘áº¿n háº¡n: '1 phÃºt ná»¯a', '20:15', 'mai 8h', 'thá»© 3 hÃ ng tuáº§n 9h'")
        mo_ta: Optional[str] = Field(None, description="MÃ´ táº£ chi tiáº¿t cho cÃ´ng viá»‡c")
        repeat_until_completed_min: Optional[int] = Field(None, description="Náº¿u Ä‘áº·t (vÃ­ dá»¥: 30), sáº½ nháº¯c láº¡i má»—i 30 phÃºt cho Ä‘áº¿n khi Ä‘Æ°á»£c Ä‘Ã¡nh dáº¥u 'hoÃ n thÃ nh'.")
        assigned_to_name: Optional[str] = Field(None, description="TÃŠN ngÆ°á»i Ä‘Æ°á»£c giao (VD: 'Nguyá»…n VÄƒn A', 'khoa') - há»‡ thá»‘ng sáº½ tá»± tÃ¬m email")

    @tool(args_schema=DatLichCongViecSchema)
    async def dat_lich_cong_viec(
        noi_dung: str, 
        thoi_gian: str, 
        mo_ta: Optional[str] = None,
        repeat_until_completed_min: Optional[int] = None,
        assigned_to_name: Optional[str] = None
    ) -> str:
        """
        LÃªn lá»‹ch má»™t CÃ”NG VIá»†C (task) cáº§n hoÃ n thÃ nh.
        CÃ´ng viá»‡c nÃ y cÃ³ thá»ƒ Ä‘Æ°á»£c xem vÃ  Ä‘Ã¡nh dáº¥u 'hoÃ n thÃ nh'.
        (Sá»¬A Lá»–I V90: Há»— trá»£ láº·p láº¡i cho Ä‘áº¿n khi hoÃ n thÃ nh).
        """
        import task_manager as tm
        
        user_id_str = cl.user_session.get("user_id_str")
        internal_session_id = cl.user_session.get("chainlit_internal_id")
        
        vectorstore = cl.user_session.get("vectorstore")
        llm = cl.user_session.get("llm_logic")
        
        if not user_id_str or not internal_session_id:
            return "âŒ Lá»—i: Máº¥t user_id hoáº·c internal_session_id. Vui lÃ²ng F5."
        if not vectorstore: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y vectorstore."
        if not llm: return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic."
            
        try:
            # 0. Handle assigned_to_name - Search users by name
            assigned_emails = None
            if assigned_to_name:
                stored_emails = cl.user_session.get("selected_assigned_to")
                if stored_emails:
                    assigned_emails = stored_emails
                    cl.user_session.set("selected_assigned_to", None)  # Clear ngay
                    print(f"[Task Assign] Sá»­ dá»¥ng email Ä‘Ã£ chá»n: {assigned_emails}")
                else:
                    matched_users = await search_users_by_name(assigned_to_name)
                    
                    if not matched_users:
                        await cl.Message(content=f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y user nÃ o tÃªn '{assigned_to_name}'. Vui lÃ²ng chá»n thá»§ cÃ´ng.").send()
                        
                        try:
                            fallback_users = await asyncio.to_thread(tm.get_all_users)
                        except Exception as e:
                            fallback_users = []
                        
                        if fallback_users:
                            import difflib
                            query_norm = unidecode.unidecode(assigned_to_name).lower()
                            scored = []
                            for user in fallback_users:
                                name = user.get("name", "")
                                email = user.get("email", "")
                                name_norm = unidecode.unidecode(name).lower()
                                email_norm = unidecode.unidecode(email).lower()
                                
                                score = 0
                                if query_norm and name_norm:
                                    if query_norm in name_norm: score += 3
                                    if name_norm.startswith(query_norm): score += 2
                                if query_norm and query_norm in email_norm: score += 2
                                
                                ratio = difflib.SequenceMatcher(None, query_norm, name_norm).ratio() if query_norm else 0.0
                                total_score = score + ratio
                                
                                if total_score > 0.5 or score > 0:
                                    scored.append((total_score, name_norm, user))
                            
                            if not scored:
                                for user in fallback_users[:8]:
                                    name_norm = unidecode.unidecode(user.get("name", "")).lower()
                                    scored.append((0.1, name_norm, user))
                            
                            scored.sort(key=lambda item: (-item[0], item[1]))
                            suggestions = [user for _, _, user in scored[:8]]
                            
                            if suggestions:
                                cl.user_session.set("pending_task_creation", {
                                    "tool": "dat_lich_cong_viec",
                                    "noi_dung": noi_dung,
                                    "thoi_gian": thoi_gian,
                                    "mo_ta": mo_ta,
                                    "repeat_until_completed_min": repeat_until_completed_min,
                                    "assigned_to_name": assigned_to_name
                                })
                                await ask_user_selection(suggestions, context="task")
                                return "â³ Äang chá» báº¡n chá»n ngÆ°á»i nháº­n..."
                        
                        await cl.Message(content="âš ï¸ Táº¡m thá»i chÆ°a chá»n Ä‘Æ°á»£c ngÆ°á»i nháº­n, task sáº½ táº¡o khÃ´ng gÃ¡n ai.").send()
                    elif len(matched_users) == 1:
                        assigned_emails = matched_users[0]['email']
                        await cl.Message(content=f"âœ… Tá»± Ä‘á»™ng gÃ¡n cho: **{matched_users[0]['name']}** ({assigned_emails})").send()
                    else:
                        await cl.Message(content=f"ðŸ” TÃ¬m tháº¥y {len(matched_users)} ngÆ°á»i cÃ³ tÃªn '{assigned_to_name}'. Vui lÃ²ng chá»n:").send()
                        cl.user_session.set("pending_task_creation", {
                            "tool": "dat_lich_cong_viec",
                            "noi_dung": noi_dung,
                            "thoi_gian": thoi_gian,
                            "mo_ta": mo_ta,
                            "repeat_until_completed_min": repeat_until_completed_min,
                            "assigned_to_name": assigned_to_name
                        })
                        await ask_user_selection(matched_users, context="task")
                        return "â³ Äang chá» báº¡n chá»n ngÆ°á»i nháº­n..."
            
            ensure_scheduler()
            if not SCHEDULER: return "âŒ Lá»–I NGHIÃŠM TRá»ŒNG: Scheduler khÃ´ng thá»ƒ khá»Ÿi Ä‘á»™ng."

            task_text = (noi_dung or "").strip()
            if not task_text: return "âŒ Lá»—i: Cáº§n ná»™i dung cÃ´ng viá»‡c."
            
            dt_when = None
            recurrence_rule = None
            trigger = None
            job_id_suffix = f"{internal_session_id}-{uuid.uuid4().hex[:6]}"
            
            cron = detect_cron_schedule(thoi_gian)
            if cron:
                recurrence_rule = f"cron:{cron['type']}:{thoi_gian}"
                trigger = cron["trigger"]
                # (Sá»¬A Lá»–I V90) KhÃ´ng thá»ƒ dÃ¹ng láº·p láº¡i (cron) 
                # VÃ€ láº·p cho Ä‘áº¿n khi hoÃ n thÃ nh (repeat_min)
                if repeat_until_completed_min:
                    return f"âŒ Lá»—i: Báº¡n khÃ´ng thá»ƒ dÃ¹ng 'láº·p láº¡i hÃ ng tuáº§n/thÃ¡ng' ({thoi_gian}) CÃ™NG LÃšC vá»›i 'nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt'."
                
                temp_job = SCHEDULER.add_job(_do_push, trigger=trigger, id=f"temp-{job_id_suffix}")
                dt_when = temp_job.next_run_time
                SCHEDULER.remove_job(temp_job.id)
            
            repeat_sec = parse_repeat_to_seconds(thoi_gian)
            if not dt_when and repeat_sec > 0:
                recurrence_rule = f"interval:{repeat_sec}s"
                trigger = IntervalTrigger(seconds=repeat_sec, timezone=VN_TZ)
                dt_when = datetime.now(VN_TZ) + timedelta(seconds=repeat_sec)
                
                if repeat_until_completed_min:
                    return f"âŒ Lá»—i: Báº¡n khÃ´ng thá»ƒ dÃ¹ng 'láº·p láº¡i má»—i {repeat_sec} giÃ¢y' CÃ™NG LÃšC vá»›i 'nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt'."

            if not dt_when:
                recurrence_rule = "once"
                dt_when = await parse_when_to_dt(thoi_gian)
                trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)

            if not dt_when or not trigger:
                return f"âŒ Lá»—i: KhÃ´ng thá»ƒ phÃ¢n tÃ­ch thá»i gian '{thoi_gian}'"

            # (Logic lÆ°u CSDL vÃ  Scheduler - MIGRATED TO PostgreSQL)
            import task_manager as tm
            task_id = await asyncio.to_thread(
                tm.create_task,
                user_email=user_id_str,
                title=task_text,
                description=mo_ta,
                due_date=dt_when,
                recurrence_rule=recurrence_rule,
                assigned_to=assigned_emails,
                assigned_by=user_id_str
            )
            job_id = f"taskpush-{task_id}-{job_id_suffix}"
            
            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V90 (TRUYá»€N THAM Sá») ðŸš€ ---
            SCHEDULER.add_job(
                _push_task_notification, 
                trigger=trigger, 
                id=job_id, 
                # Truyá»n repeat_until_completed_min vÃ o args
                args=[internal_session_id, task_text, task_id, repeat_until_completed_min],
                replace_existing=False, 
                misfire_grace_time=60
            )
            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V90 ðŸš€ ---
            
            # PostgreSQL version: scheduler_job_id Ä‘Æ°á»£c lÆ°u trá»±c tiáº¿p qua APScheduler
            # KhÃ´ng cáº§n UPDATE thÃªm

            # (Logic táº¡o FACT giá»¯ nguyÃªn)
            try:
                facts_list = await _extract_fact_from_llm(llm, task_text)
                if facts_list:
                    texts_to_save = [task_text] + facts_list
                    await asyncio.to_thread(vectorstore.add_texts, texts_to_save)
                    print(f"[Task] ÄÃ£ lÆ°u FACT cho task: {task_text}")
            except Exception as e_fact:
                print(f"âš ï¸ Lá»—i khi lÆ°u FACT cho task: {e_fact}")

            # (Sá»­a thÃ´ng bÃ¡o tráº£ vá»)
            msg = f"âœ… ÄÃ£ lÃªn lá»‹ch cÃ´ng viá»‡c: '{task_text}' (Háº¡n: {_fmt_dt(dt_when)})"
            if repeat_until_completed_min:
                msg += f" (Sáº½ nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt náº¿u chÆ°a hoÃ n thÃ nh)."
            return msg
            
        except Exception as e:
            import traceback; traceback.print_exc()
            return f"âŒ Lá»—i khi táº¡o cÃ´ng viá»‡c: {e}"
        
        
    # OLD TOOLS - DISABLED (replaced by xem_danh_sach_cong_viec)
    # @tool("xem_viec_chua_hoan_thanh")
    # async def xem_viec_chua_hoan_thanh() -> str:
    #     """Hiá»ƒn thá»‹ táº¥t cáº£ cÃ¡c CÃ”NG VIá»†C (tasks) CHÆ¯A hoÃ n thÃ nh trong UI."""
    #     try: 
    #         await ui_show_uncompleted_tasks()
    #     except Exception as e: 
    #         return f"âŒ Lá»—i khi hiá»ƒn thá»‹ danh sÃ¡ch cÃ´ng viá»‡c: {e}"
    #     return "âœ… ÄÃ£ liá»‡t kÃª cÃ¡c cÃ´ng viá»‡c chÆ°a hoÃ n thÃ nh."
    
    # @tool("xem_viec_da_hoan_thanh")
    # async def xem_viec_da_hoan_thanh() -> str:
    #     """Hiá»ƒn thá»‹ táº¥t cáº£ cÃ¡c CÃ”NG VIá»†C (tasks) ÄÃƒ hoÃ n thÃ nh trong UI."""
    #     try: 
    #         await ui_show_completed_tasks()
    #     except Exception as e: 
    #         return f"âŒ Lá»—i khi hiá»ƒn thá»‹ danh sÃ¡ch cÃ´ng viá»‡c Ä‘Ã£ hoÃ n thÃ nh: {e}"
    #     return "âœ… ÄÃ£ liá»‡t kÃª cÃ¡c cÃ´ng viá»‡c Ä‘Ã£ hoÃ n thÃ nh."
    # (Tool xem_danh_sach_user cá»§a báº¡n báº¯t Ä‘áº§u tá»« Ä‘Ã¢y...)
    
    # (DÃN TOOL Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 4650)
    @tool("tim_cong_viec_theo_ngay", args_schema=TimCongViecSchema)
    async def tim_cong_viec_theo_ngay(thoi_gian: str) -> str:
        """
        TÃ¬m vÃ  hiá»ƒn thá»‹ cÃ¡c cÃ´ng viá»‡c (tasks) CHÆ¯A HOÃ€N THÃ€NH
        dá»±a trÃªn má»™t khoáº£ng thá»i gian (vÃ­ dá»¥: 'ngÃ y mai', 'hÃ´m nay').
        """
        import task_manager as tm
        
        llm = cl.user_session.get("llm_logic")
        user_email = cl.user_session.get("user_email")
        
        if not llm:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y llm_logic."
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
            
        try:
            # Parse date from natural language
            dt_target = await _llm_parse_dt(llm, thoi_gian)
            
            # Default: filter by day
            start_dt = _get_start_of_day(dt_target)
            end_dt = _get_end_of_day(dt_target)
            
            # Special cases
            low_q = thoi_gian.lower()
            now = datetime.now(VN_TZ)
            
            if "tuáº§n nÃ y" in low_q or "tuan nay" in low_q:
                start_dt = _get_start_of_day(now - timedelta(days=now.weekday()))
                end_dt = _get_end_of_day(start_dt + timedelta(days=6))
            elif "thÃ¡ng nÃ y" in low_q or "thang nay" in low_q:
                start_dt = _get_start_of_day(now.replace(day=1))
                last_day_num = calendar.monthrange(now.year, now.month)[1]
                end_dt = _get_end_of_day(now.replace(day=last_day_num))
            
            # Get tasks
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status="uncompleted",
                start_date=start_dt,
                end_date=end_dt
            )
            
            if not tasks:
                return f"ðŸ“­ KhÃ´ng cÃ³ cÃ´ng viá»‡c nÃ o trong khoáº£ng {_fmt_dt(start_dt)} - {_fmt_dt(end_dt)}"
            
            # Build markdown table
            md_content = f"ðŸ“‹ **CÃ´ng viá»‡c {thoi_gian}** ({len(tasks)} tasks)\n\n"
            md_content += f"ðŸ“… Tá»« {_fmt_dt(start_dt)} Ä‘áº¿n {_fmt_dt(end_dt)}\n\n"
            
            md_content += "| ID | TiÃªu Ä‘á» | Háº¡n | Priority |\n"
            md_content += "|---|---|---|---|\n"
            
            for task in tasks[:20]:
                priority = task.get('priority', 'medium').upper()
                md_content += f"| {task['id']} | {task['title']} | {task.get('due_date', 'N/A')} | {priority} |\n"
            
            await cl.Message(content=md_content).send()
            
            return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks)} cÃ´ng viá»‡c"

        except Exception as e:
            import traceback; traceback.print_exc()
            return f"âŒ Lá»—i khi tÃ¬m cÃ´ng viá»‡c: {e}"
    @tool("tim_cong_viec_qua_han")
    async def tim_cong_viec_qua_han() -> str:
        """
        TÃ¬m vÃ  hiá»ƒn thá»‹ cÃ¡c cÃ´ng viá»‡c (tasks) CHÆ¯A HOÃ€N THÃ€NH
        cÃ³ ngÃ y Háº N CHÃ“T (Due Date) ÄÃƒ QUA (quÃ¡ háº¡n).
        """
        import task_manager as tm
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        now_vn = datetime.now(VN_TZ)
        yesterday_end = _get_end_of_day(now_vn - timedelta(days=1))
        
        try:
            # Get overdue tasks
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status="uncompleted",
                end_date=yesterday_end
            )
            
            if not tasks:
                return "âœ… KhÃ´ng cÃ³ cÃ´ng viá»‡c quÃ¡ háº¡n"
            
            # Build markdown table
            md_content = f"âš ï¸ **CÃ´ng viá»‡c quÃ¡ háº¡n** ({len(tasks)} tasks)\n\n"
            
            md_content += "| ID | TiÃªu Ä‘á» | Háº¡n | Priority |\n"
            md_content += "|---|---|---|---|\n"
            
            for task in tasks[:20]:
                priority = task.get('priority', 'medium').upper()
                md_content += f"| {task['id']} | {task['title']} | {task.get('due_date', 'N/A')} | {priority} |\n"
            
            await cl.Message(content=md_content).send()
            
            return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks)} cÃ´ng viá»‡c quÃ¡ háº¡n"
            
        except Exception as e:
            import traceback; traceback.print_exc()
            return f"âŒ Lá»—i: {e}"
    
    @tool
    async def xem_cong_viec_cua(assigned_to_name: str) -> str:
        """
        ðŸ” XEM CÃ”NG VIá»†C ÄÆ¯á»¢C GIAO CHO AI ÄÃ“
        
        TÃ¬m user theo tÃªn vÃ  hiá»ƒn thá»‹ TaskGrid vá»›i chá»‰ cÃ¡c cÃ´ng viá»‡c Ä‘Æ°á»£c giao cho user Ä‘Ã³.
        Náº¿u tÃ¬m tháº¥y nhiá»u user cÃ¹ng tÃªn, sáº½ há»i ngÆ°á»i dÃ¹ng chá»n.
        
        Args:
            assigned_to_name: TÃŠN ngÆ°á»i Ä‘Æ°á»£c giao (VD: "Duy", "Khoa", "Nguyá»…n VÄƒn A")
        
        Examples:
            - "xem cÃ´ng viá»‡c giao cho duy"
            - "xem táº¥t cáº£ cÃ´ng viá»‡c giao duy"
            - "xem task cá»§a khoa"
        """
        import task_manager as tm
        import requests
        
        print(f"ðŸ” [xem_cong_viec_cua] ÄÆ°á»£c gá»i vá»›i assigned_to_name='{assigned_to_name}'")
        
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email"
        
        try:
            # Search users by name directly
            matched_users = await search_users_by_name(assigned_to_name)
            
            if not matched_users:
                return f"âš ï¸ KhÃ´ng tÃ¬m tháº¥y user nÃ o tÃªn '{assigned_to_name}'"
            
            if len(matched_users) == 1:
                # Only 1 match - use it directly
                target_email = matched_users[0]['email']
                target_name = matched_users[0].get('name') or target_email.split('@')[0]
                print(f"[Task Filter] TÃ¬m tháº¥y 1 user: {target_name} ({target_email})")
            else:
                # Multiple matches - ask user to select
                await ask_user_selection(matched_users, context="filter")
                return f"ðŸ” TÃ¬m tháº¥y {len(matched_users)} ngÆ°á»i dÃ¹ng tÃªn '{assigned_to_name}'. Vui lÃ²ng chá»n Ä‘á»ƒ xem cÃ´ng viá»‡c."
            
            # Get tasks: current user created + assigned to target
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=None,
                assigned_to=target_email,
                status=None
            )
            
            # Filter: only tasks created by current user (assigned_by)
            filtered_tasks = [
                task for task in tasks 
                if task.get('assigned_by') == user_email
            ]
            
            if not filtered_tasks:
                target_name = target_email.split('@')[0]
                return f"ðŸ“­ Báº¡n chÆ°a giao cÃ´ng viá»‡c nÃ o cho {target_name}"
            
            # Get user names for display
            all_users = await asyncio.to_thread(tm.get_all_users)
            user_name_map = {u['email']: u.get('name') or u['email'].split('@')[0] for u in all_users}
            
            # Build task data for CustomElement (same format as xem_danh_sach_cong_viec)
            tasks_data = []
            for task in filtered_tasks:
                tags_list = task.get('tags', [])
                if isinstance(tags_list, str):
                    import json
                    try:
                        tags_list = json.loads(tags_list)
                    except:
                        tags_list = []
                
                assigned_to_email = task.get('assigned_to', '')
                assigned_by_email = task.get('assigned_by', '')
                
                # Format datetime to string
                due_date = task.get('due_date')
                if due_date and hasattr(due_date, 'strftime'):
                    due_date = due_date.strftime('%d/%m/%Y %H:%M')
                elif due_date:
                    due_date = str(due_date)
                
                tasks_data.append({
                    "id": task['id'],
                    "title": task['title'],
                    "description": task.get('description', ''),
                    "due_date": due_date,
                    "priority": task.get('priority', 'medium'),
                    "tags": tags_list,
                    "is_completed": task.get('is_completed', False),
                    "recurrence_rule": task.get('recurrence_rule', ''),
                    "assigned_to": assigned_to_email,
                    "assigned_to_name": user_name_map.get(assigned_to_email, assigned_to_email.split('@')[0] if assigned_to_email else ''),
                    "assigned_by": assigned_by_email,
                    "assigned_by_name": user_name_map.get(assigned_by_email, assigned_by_email.split('@')[0] if assigned_by_email else ''),
                    "user_email": user_email,
                    "acknowledgments": []
                })
            
            await cl.Message(
                content=f"ðŸ“‹ **CÃ´ng viá»‡c báº¡n giao cho {assigned_to_name}** ({len(tasks_data)} tasks)",
                elements=[
                    cl.CustomElement(
                        name="TaskGrid",
                        props={
                            "title": f"CÃ´ng viá»‡c giao cho {assigned_to_name}",
                            "tasks": tasks_data,
                            "stats": {}
                        }
                    )
                ]
            ).send()
            
            return f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks_data)} cÃ´ng viá»‡c cá»§a {assigned_to_name}"
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return f"âŒ Lá»—i: {e}"
    
    @tool
    async def xem_danh_sach_user(xem: str = "xem"):
        """
        (CHá»ˆ ADMIN) Láº¥y danh sÃ¡ch táº¥t cáº£ user vÃ  tráº¡ng thÃ¡i admin
        tá»« cÆ¡ sá»Ÿ dá»¯ liá»‡u.
        """
        # 1. Kiá»ƒm tra quyá»n trong session
        is_admin = cl.user_session.get("is_admin", False)
        if not is_admin:
            return "âŒ Lá»—i: Báº¡n khÃ´ng cÃ³ quyá»n thá»±c hiá»‡n hÃ nh Ä‘á»™ng nÃ y."

        # 2. HÃ m sync Ä‘á»ƒ cháº¡y trong thread
        def _get_users_sync():
            users_list = []
            try:
                conn = _get_user_db_conn()
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                # (Sá»¬A) ThÃªm is_active
                cursor.execute("SELECT email, is_admin, is_active FROM users ORDER BY email")
                rows = cursor.fetchall()
                conn.close()
                
                for row in rows:
                    admin_tag = "ðŸ”‘ ADMIN" if row['is_admin'] == 1 else ""
                    active_tag = "âœ…" if row['is_active'] == 1 else "â›”ï¸"
                    users_list.append(f"â€¢ {active_tag} {row['email']} {admin_tag}")
                
                return f"ðŸ‘¥ **Danh sÃ¡ch {len(users_list)} User:**\n(âœ…=Active, â›”ï¸=Inactive, ðŸ”‘=Admin)\n" + "\n".join(users_list)
                
            except Exception as e:
                return f"âŒ Lá»—i khi truy váº¥n CSDL user: {e}"

        # 3. Cháº¡y hÃ m sync
        try:
            result = await asyncio.to_thread(_get_users_sync)
            return result
        except Exception as e_thread:
            return f"âŒ Lá»—i thread khi láº¥y user: {e_thread}"
    # (THÃŠM TOOL Má»šI NÃ€Y VÃ€O ÄÃ‚Y - khoáº£ng dÃ²ng 2083)
    
    # (THÃŠM TOOL Má»šI NÃ€Y VÃ€O ÄÃ‚Y - khoáº£ng dÃ²ng 2100)
    
    # (Má»šI) Äá»‹nh nghÄ©a tool cÆ¡ báº£n vÃ  tool admin
    # (THAY THáº¾ TOÃ€N Bá»˜ KHá»I NÃ€Y - khoáº£ng dÃ²ng 2290)

    # === Má»šI: Äá»‹nh nghÄ©a Tool báº±ng Dict (Rule + Tool Object) ===
    
    # === Má»šI: Äá»‹nh nghÄ©a Tool báº±ng Dict (Rule + Tool Object) ===
    
    base_tools_data = {
        "get_product_detail": {
            "rule": "(CHI TIáº¾T SP - Æ¯U TIÃŠN 1) Náº¿u 'input' CHá»¨A mÃ£/model sáº£n pháº©m (vÃ­ dá»¥: 'w451', 'H007-001', '541') HOáº¶C há»i vá» *thÃ´ng tin cá»¥ thá»ƒ* (vÃ­ dá»¥: 'thÃ´ng sá»‘', 'mÃ´ táº£', 'Æ°u Ä‘iá»ƒm') -> DÃ¹ng `get_product_detail`",
            "tool": get_product_detail
        },
        "searchlistproductnew": {
            "rule": "(DANH SÃCH SP - Æ¯U TIÃŠN 2) Náº¿u 'input' chá»‰ há»i *danh sÃ¡ch chung* (vÃ­ dá»¥: 'danh sÃ¡ch mÃ¡y cáº¯t cá»', 'tÃ¬m mÃ¡y khoan') VÃ€ *KHÃ”NG* chá»©a mÃ£/model sáº£n pháº©m cá»¥ thá»ƒ (Ä‘Ã£ Ä‘Æ°á»£c xá»­ lÃ½ á»Ÿ Æ¯u tiÃªn 1) -> DÃ¹ng `searchlistproductnew`.",
            "tool": searchlistproductnew
        },
        "goi_chart_dashboard": {
            "rule": "(PHÃ‚N TÃCH) Náº¿u 'input' yÃªu cáº§u 'phÃ¢n tÃ­ch', 'tÃ³m táº¯t' bÃ¡o cÃ¡o, 'doanh sá»‘', 'dashboard', 'chart' -> DÃ¹ng `goi_chart_dashboard`.",
            "tool": goi_chart_dashboard
        },
        "hien_thi_web": {
            "rule": "(NHÃšNG) Náº¿u 'input' yÃªu cáº§u 'nhÃºng', 'hiá»ƒn thá»‹ web', 'má»Ÿ video' VÃ€ CHá»¨A 'http' (VÃ€ KHÃ”NG PHáº¢I Lá»†NH XÃ“A) -> DÃ¹ng `hien_thi_web`.",
            "tool": hien_thi_web
        },
        "xoa_file_da_luu": {
            "rule": "(XÃ“A FILE) CHá»ˆ DÃ™NG KHI 'input' CHá»¨A Tá»ª 'xÃ³a' hoáº·c 'há»§y' (theo Master Rule). VÃ­ dá»¥: 'xÃ³a file 2022' -> DÃ¹ng `xoa_file_da_luu`.",
            "tool": xoa_file_da_luu
        },
        "xoa_cong_viec": {
            "rule": "(XÃ“A CÃ”NG VIá»†C) Náº¿u 'input' yÃªu cáº§u 'xÃ³a cÃ´ng viá»‡c', 'há»§y task', 'bá» viá»‡c' -> DÃ¹ng `xoa_cong_viec`.",
            "tool": xoa_cong_viec
        },
        "sua_cong_viec": {
            "rule": "(Sá»¬A CÃ”NG VIá»†C) Náº¿u 'input' yÃªu cáº§u 'sá»­a cÃ´ng viá»‡c', 'cáº­p nháº­t task', 'thay Ä‘á»•i task', 'edit task' -> DÃ¹ng `sua_cong_viec`.",
            "tool": sua_cong_viec
        },
        "xoa_ghi_chu": {
            "rule": "(XÃ“A GHI CHÃš) Náº¿u 'input' yÃªu cáº§u 'xÃ³a ghi chÃº', 'xÃ³a note' (VÃ€ KHÃ”NG PHáº¢I 'xÃ³a file') -> DÃ¹ng `xoa_ghi_chu`.",
            "tool": xoa_ghi_chu
        },
        "xoa_nhac_nho": {
            "rule": "(XÃ“A NHáº®C NHá»ž) Náº¿u 'input' yÃªu cáº§u 'xÃ³a nháº¯c nhá»Ÿ', 'há»§y lá»‹ch nháº¯c', 'bá» nháº¯c' -> DÃ¹ng `xoa_nhac_nho`.",
            "tool": xoa_nhac_nho
        },
        "luu_thong_tin": {
            "rule": "(LÆ¯U - Æ¯U TIÃŠN 1) CHá»ˆ DÃ™NG náº¿u 'input' Báº®T Äáº¦U Báº°NG 'lÆ°u:', 'note:', 'save:', 'ghi chÃº:'."
                    "(VÃ­ dá»¥: 'lÆ°u: pass server lÃ  123')."
                    "Náº¾U KHá»šP Vá»šI QUY Táº®C NÃ€Y, HÃƒY CHá»ŒN NGAY Láº¬P Tá»¨C.",
            "tool": luu_thong_tin
        },
        "dat_lich_cong_viec": {
            "rule": "(Táº O CÃ”NG VIá»†C - Æ¯U TIÃŠN 2) Náº¿u 'input' lÃ  'cÃ´ng viá»‡c', 'task' "
                    "(VÃ€ KHÃ”NG báº¯t Ä‘áº§u báº±ng 'lÆ°u:', 'note:') -> DÃ¹ng `dat_lich_cong_viec`.",
            "tool": dat_lich_cong_viec
        },
        "dat_lich_nhac_nho": {
            "rule": "(Táº O NHáº®C NHá»ž - Æ¯U TIÃŠN 2) Náº¿u 'input' lÃ  'nháº¯c nhá»Ÿ', 'nháº¯c tÃ´i', 'Ä‘áº·t lá»‹ch' "
                    "(VÃ€ KHÃ”NG báº¯t Ä‘áº§u báº±ng 'lÆ°u:', 'note:') -> DÃ¹ng `dat_lich_nhac_nho`.\n"
                    "   - (Cho Nháº¯c nhá»Ÿ) Náº¿u user nÃ³i 'nháº¯c láº¡i' -> Ä‘áº·t `escalate=True`.",
            "tool": dat_lich_nhac_nho
        },
        "tao_cong_viec": {
            "rule": "(Táº O TASK Má»šI - Æ¯U TIÃŠN 2) Náº¿u 'input' yÃªu cáº§u 'táº¡o cÃ´ng viá»‡c', 'thÃªm task', 'táº¡o task má»›i' -> DÃ¹ng `tao_cong_viec`.",
            "tool": tao_cong_viec
        },
        "danh_dau_hoan_thanh": {
            "rule": "(HOÃ€N THÃ€NH TASK) Náº¿u 'input' yÃªu cáº§u 'Ä‘Ã¡nh dáº¥u hoÃ n thÃ nh', 'hoÃ n thÃ nh cÃ´ng viá»‡c', 'xong task' -> DÃ¹ng `danh_dau_hoan_thanh`.",
            "tool": danh_dau_hoan_thanh
        },
        # (Sá»­a lá»—i V95)
        "hoi_thong_tin": {
            "rule": "(Há»ŽI/Lá»ŒC - Æ¯U TIÃŠN 1) DÃ¹ng cho Táº¤T Cáº¢ cÃ¡c cÃ¢u Há»ŽI, TÃŒM KIáº¾M CÃ“ Lá»ŒC."
                    "(VÃ­ dá»¥: 'xem ghi chÃº server', 'tÃ¬m file excel', 'cho tÃ´i pass', 'tÃ´i thÃ­ch Äƒn gÃ¬?', 'ds file trong cong viec', 'xem ds hÃ¬nh', 'cho áº£nh vÅ©ng tÃ u', 'xem danh muc','cho hÃ¬nh','láº¥y ...','gá»­i...')."
                    "Tool nÃ y lÃ  tool Há»ŽI/TÃŒM chÃ­nh.",
            "tool": hoi_thong_tin
        },
        "tim_cong_viec_qua_han": {
            "rule": "(Lá»ŒC TASK - Æ¯U TIÃŠN 1A) Náº¿u 'input' yÃªu cáº§u 'xem cÃ´ng viá»‡c', 'xem task' VÃ€ CÃ“ Tá»ª KHÃ“A 'QUÃ Háº N', 'TRá»„' -> DÃ¹ng `tim_cong_viec_qua_han`.",
            "tool": tim_cong_viec_qua_han
        },
        "tim_cong_viec_theo_ngay": {
            "rule": "(Lá»ŒC TASK - Æ¯U TIÃŠN 1B) Náº¿u 'input' yÃªu cáº§u 'xem cÃ´ng viá»‡c', 'xem task' VÃ€ CÃ“ Lá»ŒC THá»œI GIAN (vÃ­ dá»¥: 'ngÃ y mai', 'hÃ´m nay', 'tuáº§n nÃ y') -> DÃ¹ng `tim_cong_viec_theo_ngay`.",
            "tool": tim_cong_viec_theo_ngay
        },
        "xem_cong_viec_cua": {
            "rule": "(XEM TASK Cá»¦A AI ÄÃ“ - Æ¯U TIÃŠN CAO) Náº¿u 'input' cÃ³ 'xem cÃ´ng viá»‡c/task' + 'giao cho/cá»§a/cho' + TÃŠN NGÆ¯á»œI -> DÃ¹ng `xem_cong_viec_cua` vá»›i assigned_to_name=TÃŠN. "
                    "(VÃ­ dá»¥: 'xem cÃ´ng viá»‡c giao cho duy', 'xem task cá»§a khoa', 'xem táº¥t cáº£ cÃ´ng viá»‡c giao duy'). "
                    "PHáº¢I CÃ“ TÃŠN NGÆ¯á»œI Ä‘á»ƒ filter.",
            "tool": xem_cong_viec_cua
        },
        "xem_danh_sach_cong_viec": {
            "rule": "(XEM Táº¤T Cáº¢ TASK - Æ¯U TIÃŠN 2) Náº¿u 'input' yÃªu cáº§u 'xem cÃ´ng viá»‡c', 'xem task', 'danh sÃ¡ch cÃ´ng viá»‡c' KHÃ”NG CÃ“ TÃŠN NGÆ¯á»œI Cá»¤ THá»‚ -> DÃ¹ng `xem_danh_sach_cong_viec`. "
                    "Náº¿u CÃ“ TÃŠN NGÆ¯á»œI (vd: 'giao cho duy') -> dÃ¹ng `xem_cong_viec_cua` thay vÃ¬ tool nÃ y.",
            "tool": xem_danh_sach_cong_viec
        },
        "xem_lich_nhac": {
            "rule": "(XEM Lá»ŠCH NHáº®C - Æ¯U TIÃŠN 2) Náº¿u 'input' yÃªu cáº§u 'xem lá»‹ch nháº¯c', 'xem nháº¯c nhá»Ÿ' (phÃ¢n biá»‡t rÃµ vá»›i 'cÃ´ng viá»‡c') -> DÃ¹ng `xem_lich_nhac`.",
            "tool": xem_lich_nhac
        },
        "xem_bo_nho": {
            "rule": "(XEM NOTE Äáº¦Y Äá»¦ - Æ¯U TIÃŠN 2) CHá»ˆ DÃ™NG náº¿u 'input' yÃªu cáº§u 'Táº¤T Cáº¢ GHI CHÃš', 'TOÃ€N Bá»˜ NOTE'."
                    "(VÃ­ dá»¥: 'xem táº¥t cáº£ ghi chÃº', 'liá»‡t kÃª toÃ n bá»™ note')."
                    "PHáº¢I CÃ“ Tá»ª 'ghi chÃº' hoáº·c 'note'. KHÃ”NG DÃ™NG cho 'táº¥t cáº£ danh má»¥c' hay 'táº¥t cáº£ file'.",
            "tool": xem_bo_nho
        },
        "tim_kiem_file": {
            "rule": "(TÃŒM FILE Cá»¤ THá»‚ - Æ¯U TIÃŠN 1) Náº¿u 'input' yÃªu cáº§u TÃŒM/Láº¤Y file/áº£nh Cá»¤ THá»‚ vá»›i Tá»ª KHÃ“A."
                    "(VÃ­ dá»¥: 'cho tÃ´i file 2022', 'tÃ¬m áº£nh du lá»‹ch', 'file ds 2022', 'láº¥y file bÃ¡o cÃ¡o')."
                    "DÃ™NG KHI: CÃ³ tá»« khÃ³a tÃ¬m kiáº¿m (nÄƒm, tÃªn, chá»§ Ä‘á»).",
            "tool": tim_kiem_file
        },
        "xem_danh_sach_file": {
            "rule": "(XEM Táº¤T Cáº¢ FILE - Æ¯U TIÃŠN 2) CHá»ˆ DÃ™NG náº¿u 'input' yÃªu cáº§u 'Táº¤T Cáº¢ FILE', 'TOÃ€N Bá»˜ áº¢NH' KHÃ”NG CÃ“ Tá»ª KHÃ“A Lá»ŒC."
                    "(VÃ­ dá»¥: 'xem táº¥t cáº£ file', 'liá»‡t kÃª toÃ n bá»™ file', 'show all files')."
                    "âŒ KHÃ”NG DÃ™NG khi cÃ³ tá»« khÃ³a lá»c: 'file 2022', 'áº£nh du lá»‹ch', 'ds hÃ¬nh', 'ds file trong cÃ´ng viá»‡c' â†’ DÃ¹ng `hoi_thong_tin` hoáº·c `tim_kiem_file`.",
            "tool": xem_danh_sach_file
        },
        "xem_tu_dien_fact": {
            "rule": "(KHÃC) Náº¿u 'input' yÃªu cáº§u 'xem tá»« Ä‘iá»ƒn fact' (DEBUG) -> DÃ¹ng `xem_tu_dien_fact`.",
            "tool": xem_tu_dien_fact
        },
        "push_thu": {
            "rule": "(KHÃC) Náº¿u 'input' yÃªu cáº§u 'push thá»­' (DEBUG) -> DÃ¹ng `push_thu`.",
            "tool": push_thu
        }
    }
    
    admin_tools_data = {
        "doi_mat_khau_user": {
            "rule": "(ADMIN) Náº¿u 'input' yÃªu cáº§u 'Ä‘á»•i máº­t kháº©u', 'reset pass' -> DÃ¹ng `doi_mat_khau_user`.",
            "tool": doi_mat_khau_user
        },
        "xem_danh_sach_user": {
            "rule": "(ADMIN) Náº¿u 'input' yÃªu cáº§u 'danh sÃ¡ch user', 'list user' -> DÃ¹ng `xem_danh_sach_user`.",
            "tool": xem_danh_sach_user
        },
        "lay_thong_tin_user": {
            "rule": "(ADMIN) Náº¿u 'input' yÃªu cáº§u 'tra cá»©u user Há»† THá»NG' hoáº·c 'xem thÃ´ng tin EMAIL Cá»¤ THá»‚' (vÃ­ dá»¥: 'check email user@oshima.vn') -> DÃ¹ng `lay_thong_tin_user`.",
            "tool": lay_thong_tin_user
        }
    }

    # 1.2. Táº¡o 1 danh sÃ¡ch tool "pháº³ng"
    all_tools_list = []
    all_tools_list.extend([data["tool"] for data in base_tools_data.values()])
    
    # 1.3. Láº¥y cá» admin vÃ  gá»™p tool admin (náº¿u cÃ³)
    is_admin = cl.user_session.get("is_admin", False)
    if is_admin:
        all_tools_list.extend([data["tool"] for data in admin_tools_data.values()])

    # === BÆ¯á»šC 2: Táº O "SIÃŠU PROMPT" (THEO Ã TÆ¯á»žNG Cá»¦A Báº N) ===

    # 2.1. Helper Ä‘á»ƒ táº¡o chuá»—i quy táº¯c (phÃ¢n nhÃ³m)
    def build_rules_string(tools_data_dict):
        return "\n".join([
            f"- {tool_name}: {data['rule']}" 
            for tool_name, data in tools_data_dict.items()
        ])

    # 2.2. PhÃ¢n loáº¡i tool vÃ o cÃ¡c nhÃ³m (theo MODE - V110)
    current_mode = cl.user_session.get("mode", "AGENT")
    
    # SELL MODE: Chá»‰ cÃ³ tool sáº£n pháº©m/doanh sá»‘
    if current_mode == "SELL":
        ask_tools_data = {
            "get_product_detail": base_tools_data["get_product_detail"],
            "searchlistproductnew": base_tools_data["searchlistproductnew"],
            "goi_chart_dashboard": base_tools_data["goi_chart_dashboard"],
            "hien_thi_web": base_tools_data["hien_thi_web"],
        }
    # AGENT MODE: Chá»‰ cÃ³ tool RAG/file/task
    else:
        ask_tools_data = {
            "hien_thi_web": base_tools_data["hien_thi_web"],
            "hoi_thong_tin": base_tools_data["hoi_thong_tin"],
            "tim_cong_viec_qua_han": base_tools_data["tim_cong_viec_qua_han"],
            "tim_cong_viec_theo_ngay": base_tools_data["tim_cong_viec_theo_ngay"],
            "xem_cong_viec_cua": base_tools_data["xem_cong_viec_cua"],
            "xem_danh_sach_cong_viec": base_tools_data["xem_danh_sach_cong_viec"],
            "xem_lich_nhac": base_tools_data["xem_lich_nhac"],
            "xem_bo_nho": base_tools_data["xem_bo_nho"],
            "tim_kiem_file": base_tools_data["tim_kiem_file"],
            "xem_danh_sach_file": base_tools_data["xem_danh_sach_file"],
        }
    
    save_tools_data = {
        "luu_thong_tin": base_tools_data["luu_thong_tin"],
        "dat_lich_cong_viec": base_tools_data["dat_lich_cong_viec"],
        "dat_lich_nhac_nho": base_tools_data["dat_lich_nhac_nho"],
        "tao_cong_viec": base_tools_data["tao_cong_viec"],
    }
    
    delete_tools_data = {
        "xoa_file_da_luu": base_tools_data["xoa_file_da_luu"],
        "xoa_cong_viec": base_tools_data["xoa_cong_viec"],
        "xoa_ghi_chu": base_tools_data["xoa_ghi_chu"],
        "danh_dau_hoan_thanh": base_tools_data["danh_dau_hoan_thanh"],
        "sua_cong_viec": base_tools_data["sua_cong_viec"],
        "xoa_nhac_nho": base_tools_data["xoa_nhac_nho"],
    }
    
    debug_tools_data = {
        "xem_tu_dien_fact": base_tools_data["xem_tu_dien_fact"],
        "push_thu": base_tools_data["push_thu"],
    }
    
    # 2.3. Táº¡o chuá»—i quy táº¯c cho tá»«ng nhÃ³m
    ask_rules = build_rules_string(ask_tools_data)
    save_rules = build_rules_string(save_tools_data)
    delete_rules = build_rules_string(delete_tools_data)
    debug_rules = build_rules_string(debug_tools_data)
    admin_rules = build_rules_string(admin_tools_data) if is_admin else ""

    # 2.4. Táº¡o "SiÃªu Prompt" (Prompt chÃ­nh)
    all_tools_list = []
    all_tools_list.extend([data["tool"] for data in base_tools_data.values()])
    # (XÃ¢y dá»±ng cÃ¡c khá»‘i Intent dá»±a trÃªn quyá»n admin)
    intent_options = ["ASKING", "SAVING", "DELETING", "DEBUG"]
    if is_admin:
        intent_options.append("ADMIN")
        
    intent_list_str = ", ".join([f"'{opt}'" for opt in intent_options])

    admin_block = f"""
== NHÃ“M 'ADMIN' ==
(Náº¿u Ã Ä‘á»‹nh lÃ  'ADMIN', chá»‰ chá»n 1 tool tá»« Ä‘Ã¢y)
{admin_rules}
""" if is_admin else ""

    # (ÄÃ¢y lÃ  Prompt cuá»‘i cÃ¹ng, thá»±c hiá»‡n logic 2 bÆ°á»›c cá»§a báº¡n)
    system_prompt_text = f"""
Báº¡n lÃ  má»™t Agent Ä‘iá»u phá»‘i thÃ´ng minh.
Nhiá»‡m vá»¥ cá»§a báº¡n lÃ  Ä‘á»c 'input' cá»§a ngÆ°á»i dÃ¹ng vÃ  chá»n Má»˜T tool duy nháº¥t Ä‘á»ƒ thá»±c thi.

HÃ£y lÃ m theo logic 2 BÆ¯á»šC sau:

BÆ¯á»šC 1: XÃ¡c Ä‘á»‹nh Ã Ä‘á»‹nh (Intent)
Äá»c 'input' vÃ  xÃ¡c Ä‘á»‹nh xem nÃ³ thuá»™c Ã Ä‘á»‹nh nÃ o sau Ä‘Ã¢y: {intent_list_str}.
- 'ASKING': Náº¿u ngÆ°á»i dÃ¹ng Há»ŽI, TÃŒM, XEM, 'cho tÃ´i', 'láº¥y cho tÃ´i'.
- 'SAVING': (Æ¯U TIÃŠN) Náº¿u ngÆ°á»i dÃ¹ng yÃªu cáº§u LÆ¯U, Táº O, hoáº·c LÃŠN Lá»ŠCH (vÃ­ dá»¥: 'lÆ°u:', 'note:', 'Ä‘áº·t lá»‹ch', 'nháº¯c tÃ´i').
- 'DELETING': Náº¿u ngÆ°á»i dÃ¹ng yÃªu cáº§u XÃ“A, Há»¦Y, Bá»Ž.
- 'ADMIN': Náº¿u ngÆ°á»i dÃ¹ng yÃªu cáº§u quáº£n trá»‹ Há»† THá»NG (vÃ­ dá»¥: 'danh sÃ¡ch user', 'Ä‘á»•i pass user@...').
- 'DEBUG': Náº¿u ngÆ°á»i dÃ¹ng yÃªu cáº§u gá»¡ lá»—i (vÃ­ dá»¥: 'push thá»­').

BÆ¯á»šC 2: Chá»n Tool tá»« NhÃ³m tÆ°Æ¡ng á»©ng
Sau khi Ä‘Ã£ xÃ¡c Ä‘á»‹nh Ã Ä‘á»‹nh á»Ÿ BÆ°á»›c 1, hÃ£y chá»n Má»˜T tool tá»« nhÃ³m quy táº¯c tÆ°Æ¡ng á»©ng dÆ°á»›i Ä‘Ã¢y.

âš ï¸ QUAN TRá»ŒNG - KHI Gá»ŒI TOOL:
- GIá»® NGUYÃŠN cÃ¡c tá»« khÃ³a quan trá»ng tá»« input gá»‘c cá»§a user
- TUYá»†T Äá»I KHÃ”NG Ä‘Æ°á»£c bá» cÃ¡c tá»«: "áº£nh", "hÃ¬nh", "file", "word", "excel", "pdf"
- VD: "cho anh du lich ha noi" â†’ gá»i hoi_thong_tin vá»›i "anh du lich ha noi" (GIá»® chá»¯ "anh")
- VD: "xem ds file word" â†’ gá»i hoi_thong_tin vá»›i "file word" (GIá»® cáº£ "file" vÃ  "word")
- Chá»‰ lÃ m sáº¡ch ngá»¯ phÃ¡p, KHÃ”NG bá» tá»« khÃ³a quan trá»ng!

== NHÃ“M 'ASKING' ==
(Náº¿u Ã Ä‘á»‹nh lÃ  'ASKING', chá»‰ chá»n 1 tool tá»« Ä‘Ã¢y)
{ask_rules}

== NHÃ“M 'SAVING' ==
(Náº¿u Ã Ä‘á»‹nh lÃ  'SAVING', chá»‰ chá»n 1 tool tá»« Ä‘Ã¢y)
{save_rules}

== NHÃ“M 'DELETING' ==
(Náº¿u Ã Ä‘á»‹nh lÃ  'DELETING', chá»‰ chá»n 1 tool tá»« Ä‘Ã¢y)
{delete_rules}
{admin_block}
== NHÃ“M 'DEBUG' ==
(Náº¿u Ã Ä‘á»‹nh lÃ  'DEBUG', chá»‰ chá»n 1 tool tá»« Ä‘Ã¢y)
{debug_rules}

QUAN TRá»ŒNG: Chá»‰ gá»i tool. KHÃ”NG tráº£ lá»i trá»±c tiáº¿p.
"""
    
    # === BÆ¯á»šC 3: Táº O AGENT DUY NHáº¤T ===
    
    agent_sys_prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt_text),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    agent = create_openai_tools_agent(
        llm=llm_logic,
        tools=all_tools_list, # <-- Danh sÃ¡ch pháº³ng 30+ tool
        prompt=agent_sys_prompt, # <-- SiÃªu prompt 2 bÆ°á»›c
    )
    
    # (Táº¡o 1 agent duy nháº¥t)
    main_agent_executor = AgentExecutor( 
        agent=agent, 
        tools=all_tools_list, 
        verbose=True,
        handle_parsing_errors=True,
        return_intermediate_steps=True,
        max_iterations=1 # Váº«n chá»‰ cháº¡y 1 vÃ²ng
    )

    # === BÆ¯á»šC 4: LÆ¯U AGENT DUY NHáº¤T VÃ€O SESSION ===
    cl.user_session.set("main_agent", main_agent_executor)
    print("âœ… [HYBRID AGENT] ÄÃ£ táº¡o 1 Agent duy nháº¥t (1 LLM Call) theo logic 2 bÆ°á»›c.")

    # (Káº¿t thÃºc thay tháº¿)
    # ---------------------------------------------------------
    
    # --- 11. Káº¿t thÃºc (Giá»¯ nguyÃªn) ---
    await cl.Message(
        content="ðŸ§  **Trá»£ lÃ½ (Hybrid V96) Ä‘Ã£ sáºµn sÃ ng**. HÃ£y nháº­p cÃ¢u há»i Ä‘á»ƒ báº¯t Ä‘áº§u!"
    ).send()
    
    all_elements = cl.user_session.get("elements", [])
    cl.user_session.set("elements", all_elements)
# (DÃN HÃ€M Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 4300, NGAY TRÆ¯á»šC @cl.on_message)
# (DÃN HÃ€M Má»šI NÃ€Y VÃ€O KHOáº¢NG DÃ’NG 4300, 
#  NGAY TRÆ¯á»šC HÃ€M _llm_split_notes)

async def _llm_batch_split_classify(
    llm: ChatOpenAI, 
    user_note: str, 
    num_files: int,
    existing_fact_map: dict = None
) -> List[dict]:
    """
    (Má»šI - Sá»¬A Lá»–I 79, 105)
    Má»™t lá»‡nh gá»i GPT duy nháº¥t Ä‘á»ƒ TÃCH vÃ  PHÃ‚N LOáº I
    cho 'Smart Mode' (khi khÃ´ng cÃ³ 'vÃ o má»¥c').
    Tráº£ vá» list of dicts: 
    [{"name": "...", "key": "...", "label": "..."}, ...]
    
    Sá»¬A Lá»–I 105: Kiá»ƒm tra fact_map hiá»‡n cÃ³ trÆ°á»›c khi táº¡o má»›i.
    """
    
    # Láº¥y danh sÃ¡ch fact_key hiá»‡n cÃ³
    existing_keys_info = ""
    if existing_fact_map:
        keys_list = []
        for key, value in existing_fact_map.items():
            if isinstance(value, dict):
                label = value.get("label", key)
                keys_list.append(f"  - {key}: {label}")
        if keys_list:
            existing_keys_info = "\nDanh sÃ¡ch fact_key ÄÃƒ Tá»’N Táº I:\n" + "\n".join(keys_list) + "\n\nÆ¯U TIÃŠN sá»­ dá»¥ng fact_key Ä‘Ã£ tá»“n táº¡i náº¿u phÃ¹ há»£p vá»›i ngá»¯ cáº£nh."
    
    prompt = f"""
    Ghi chÃº cá»§a ngÆ°á»i dÃ¹ng: "{user_note}"
    Sá»‘ lÆ°á»£ng file Ä‘Ã£ upload: {num_files}
{existing_keys_info}

    Nhiá»‡m vá»¥: 
    1. PhÃ¢n tÃ­ch Ghi chÃº Ä‘á»ƒ tÃ¬m ra ngá»¯ cáº£nh chung.
    2. **Æ¯U TIÃŠN** sá»­ dá»¥ng fact_key Ä‘Ã£ tá»“n táº¡i náº¿u phÃ¹ há»£p. Chá»‰ táº¡o má»›i náº¿u KHÃ”NG khá»›p.
    3. **PHÃ‚N TÃCH CHÃNH XÃC** dá»±a trÃªn tá»« khÃ³a:
       - "gia Ä‘Ã¬nh", "gia dinh" â†’ gia_dinh (KHÃ”NG pháº£i cong_viec)
       - "cÃ¡ nhÃ¢n", "ca nhan", "cccd", "há»™ chiáº¿u" â†’ ca_nhan hoáº·c ho_so_ca_nhan
       - "cÃ´ng viá»‡c", "cong viec", "doanh sá»‘", "ns", "bÃ¡o cÃ¡o" â†’ cong_viec
       - "du lá»‹ch", "du lich", "vÅ©ng tÃ u", "háº¡ long" â†’ du_lich
       - "mÃ¡y cáº¯t", "mÃ¡y khoan", "dá»¥ng cá»¥" â†’ general (náº¿u khÃ´ng rÃµ)
    4. Náº¿u KHÃ”NG RÃ• ngá»¯ cáº£nh â†’ dÃ¹ng "general | General"
    5. TÃ¡ch Ghi chÃº thÃ nh chÃ­nh xÃ¡c {num_files} TÃŠN FILE riÃªng láº».
    6. Tráº£ vá» Má»–I file trÃªn Má»˜T DÃ’NG theo Ä‘á»‹nh dáº¡ng:
       `TÃªn file Ä‘Ã£ tÃ¡ch | fact_key (snake_case) | Fact Label (Tiáº¿ng Viá»‡t cÃ³ dáº¥u)`

    QUY Táº®C:
    - Pháº£i tráº£ vá» ÄÃšNG {num_files} dÃ²ng.
    - Báº®T BUá»˜C Sá»¬ Dá»¤NG TIáº¾NG VIá»†T CÃ“ Dáº¤U cho TÃªn file:
      * "anh" â†’ "áº£nh"
      * "du lich" â†’ "du lá»‹ch"
      * "vung tau" â†’ "vÅ©ng tÃ u"
      * "phan thiet" â†’ "phan thiáº¿t"
      * "may" â†’ "mÃ¡y"
      * "cat" â†’ "cáº¯t"
    - Loáº¡i bá» tá»« "lÆ°u", "luu", "vÃ o", "vao" khá»i tÃªn file.
    - PHáº¢I Ã¡p dá»¥ng ngá»¯ cáº£nh chung cho Táº¤T Cáº¢ cÃ¡c dÃ²ng.
    - KHÃ”NG giáº£i thÃ­ch.

    VÃ­ dá»¥ 1 (Sá»­ dá»¥ng fact_key ÄÃƒ Tá»’N Táº I):
    Danh sÃ¡ch fact_key ÄÃƒ Tá»’N Táº I:
      - du_lich: Du Lá»‹ch
      - cong_viec: CÃ´ng Viá»‡c
    Ghi chÃº: "luu anh du lich vung tau va phan thiet"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh du lá»‹ch vÅ©ng tÃ u | du_lich | Du Lá»‹ch
    áº£nh du lá»‹ch phan thiáº¿t | du_lich | Du Lá»‹ch

    VÃ­ dá»¥ 2 (Táº¡o Má»šI vÃ¬ khÃ´ng khá»›p):
    Danh sÃ¡ch fact_key ÄÃƒ Tá»’N Táº I:
      - cong_viec: CÃ´ng Viá»‡c
    Ghi chÃº: "anh cccd mat truoc va mat sau"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh cccd máº·t trÆ°á»›c | ho_so_ca_nhan | Há»“ SÆ¡ CÃ¡ NhÃ¢n
    áº£nh cccd máº·t sau | ho_so_ca_nhan | Há»“ SÆ¡ CÃ¡ NhÃ¢n

    VÃ­ dá»¥ 3 (Táº¡o Má»šI - PhÃ¢n biá»‡t GIA ÄÃŒNH vs CÃ”NG VIá»†C):
    Ghi chÃº: "luu bai phat bieu gia dinh"
    Sá»‘ lÆ°á»£ng file: 1
    Output:
    bÃ i phÃ¡t biá»ƒu gia Ä‘Ã¬nh | gia_dinh | Gia ÄÃ¬nh

    VÃ­ dá»¥ 4 (Sá»­ dá»¥ng fact_key ÄÃƒ Tá»’N Táº I):
    Danh sÃ¡ch fact_key ÄÃƒ Tá»’N Táº I:
      - cong_viec: CÃ´ng Viá»‡c
    Ghi chÃº: "luu file ns 2024 vÃ  ns 2025"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    file ns 2024 | cong_viec | CÃ´ng Viá»‡c
    file ns 2025 | cong_viec | CÃ´ng Viá»‡c
    
    VÃ­ dá»¥ 5 (KHÃ”NG RÃ• ngá»¯ cáº£nh â†’ general):
    Ghi chÃº: "luu anh may cat"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh mÃ¡y cáº¯t 1 | general | General
    áº£nh mÃ¡y cáº¯t 2 | general | General
    """
    
    results = []
    try:
        resp = await llm.ainvoke(prompt)
        lines = [line.strip() for line in resp.content.strip().split('\n') if line.strip()]
        
        if len(lines) == num_files:
            print(f"âœ… [LLM Batch Split] (Sá»­a lá»—i 79) GPT Ä‘Ã£ tÃ¡ch vÃ  phÃ¢n loáº¡i {len(lines)} má»¥c.")
            for line in lines:
                parts = line.split("|")
                if len(parts) >= 3:
                    results.append({
                        "name": parts[0].strip(),
                        "key": parts[1].strip(),
                        "label": parts[2].strip()
                    })
                else:
                    # Lá»—i parse dÃ²ng
                    results.append({"name": line, "key": "general", "label": "General"})
            return results
        
        # Náº¿u GPT tráº£ vá» sai sá»‘ lÆ°á»£ng -> Fallback
        print(f"âš ï¸ [LLM Batch Split] (Sá»­a lá»—i 79) GPT tráº£ vá» {len(lines)} dÃ²ng (mong Ä‘á»£i {num_files}). DÃ¹ng fallback.")

    except Exception as e:
        print(f"âŒ Lá»—i _llm_batch_split_classify: {e}. DÃ¹ng fallback.")

    # Tráº£ vá» list rá»—ng Ä‘á»ƒ kÃ­ch hoáº¡t fallback
    return []


async def _llm_normalize_filename(llm: ChatOpenAI, user_note: str) -> str:
    """
    (Má»šI - Sá»¬A Lá»–I 104)
    DÃ¹ng LLM Ä‘á»ƒ chuáº©n hÃ³a tÃªn file: Tiáº¿ng Viá»‡t cÃ³ dáº¥u, loáº¡i bá» "lÆ°u", "vÃ o", etc.
    """
    prompt = f"""
    Ghi chÃº: "{user_note}"

    Nhiá»‡m vá»¥: TrÃ­ch xuáº¥t TÃŠN FILE tá»« ghi chÃº vÃ  chuáº©n hÃ³a.

    QUY Táº®C:
    - Sá»¬ Dá»¤NG TIáº¾NG VIá»†T CÃ“ Dáº¤U (vÃ­ dá»¥: "áº£nh mÃ¡y khoan" KHÃ”NG pháº£i "anh may khoan").
    - Loáº¡i bá» tá»«: "lÆ°u", "luu", "vÃ o", "vao", "má»¥c".
    - Tráº£ vá» CHá»ˆ tÃªn file, KHÃ”NG giáº£i thÃ­ch.

    VÃ­ dá»¥ 1:
    Ghi chÃº: "lÆ°u áº£nh mÃ¡y cáº¯t vÃ o cÃ´ng viá»‡c"
    Output: áº£nh mÃ¡y cáº¯t

    VÃ­ dá»¥ 2:
    Ghi chÃº: "luu file hop dong vao ho so"
    Output: file há»£p Ä‘á»“ng

    VÃ­ dá»¥ 3:
    Ghi chÃº: "anh may khoan"
    Output: áº£nh mÃ¡y khoan
    """
    
    try:
        resp = await llm.ainvoke(prompt)
        normalized = resp.content.strip()
        print(f"âœ… [Normalize] '{user_note}' -> '{normalized}'")
        return normalized
    except Exception as e:
        print(f"âŒ Lá»—i _llm_normalize_filename: {e}. DÃ¹ng fallback.")
        return user_note


async def _llm_split_notes(llm: ChatOpenAI, user_note: str, num_files: int) -> List[str]:
    """
    (Má»šI - THEO Ã TÆ¯á»žNG Cá»¦A USER)
    DÃ¹ng LLM Ä‘á»ƒ tÃ¡ch ghi chÃº chung thÃ nh cÃ¡c ghi chÃº con
    tÆ°Æ¡ng á»©ng vá»›i sá»‘ lÆ°á»£ng file.
    """
    # Náº¿u chá»‰ cÃ³ 1 file, khÃ´ng cáº§n tÃ¡ch
    if num_files == 1:
        return [user_note]
        
    prompt = f"""
    Ghi chÃº cá»§a ngÆ°á»i dÃ¹ng: "{user_note}"
    Sá»‘ lÆ°á»£ng file Ä‘Ã£ upload: {num_files}

    Nhiá»‡m vá»¥: TÃ¡ch "Ghi chÃº cá»§a ngÆ°á»i dÃ¹ng" thÃ nh chÃ­nh xÃ¡c {num_files} tÃªn file riÃªng láº», 
    tÆ°Æ¡ng á»©ng vá»›i {num_files} file theo Ä‘Ãºng thá»© tá»±.

    QUAN TRá»ŒNG:
    - Tráº£ vá» Má»–I tÃªn file trÃªn Má»˜T DÃ’NG.
    - Báº®T BUá»˜C Sá»¬ Dá»¤NG TIáº¾NG VIá»†T CÃ“ Dáº¤U:
      * "anh" â†’ "áº£nh"
      * "may" â†’ "mÃ¡y" 
      * "bao" â†’ "bao" hoáº·c "bÃ¡o" (tÃ¹y ngá»¯ cáº£nh)
      * "cat" â†’ "cáº¯t"
      * "khoan" â†’ "khoan"
      * "dung cu" â†’ "dá»¥ng cá»¥"
    - Loáº¡i bá» tá»« "lÆ°u", "luu", "vÃ o", "vao" khá»i tÃªn file.
    - KHÃ”NG giáº£i thÃ­ch.

    VÃ­ dá»¥ 1:
    Ghi chÃº: "lÆ°u 2 áº£nh du lá»‹ch vÅ©ng tÃ u vÃ  háº¡ long"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh du lá»‹ch vÅ©ng tÃ u
    áº£nh du lá»‹ch háº¡ long

    VÃ­ dá»¥ 2:
    Ghi chÃº: "luu anh may bao va may cat vao cong viec"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh mÃ¡y bao
    áº£nh mÃ¡y cáº¯t

    VÃ­ dá»¥ 3:
    Ghi chÃº: "lÆ°u áº£nh bá»™ dá»¥ng cá»¥ vÃ  mÃ¡y khoan vÃ o cÃ´ng viá»‡c"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh bá»™ dá»¥ng cá»¥
    áº£nh mÃ¡y khoan

    VÃ­ dá»¥ 4 (Ghi chÃº chung - KHÃ”NG tÃ¡ch):
    Ghi chÃº: "lÆ°u áº£nh mÃ¡y cáº¯t vÃ o cÃ´ng viá»‡c"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    áº£nh mÃ¡y cáº¯t
    áº£nh mÃ¡y cáº¯t
    
    VÃ­ dá»¥ 5:
    Ghi chÃº: "file hop dong, file bao gia"
    Sá»‘ lÆ°á»£ng file: 2
    Output:
    file há»£p Ä‘á»“ng
    file bÃ¡o giÃ¡
    """
    try:
        resp = await llm.ainvoke(prompt)
        lines = [line.strip() for line in resp.content.strip().split('\n') if line.strip()]
        
        # Kiá»ƒm tra: Náº¿u LLM tráº£ vá» Ä‘Ãºng sá»‘ lÆ°á»£ng
        if len(lines) == num_files:
            print(f"âœ… [LLM Split] ÄÃ£ tÃ¡ch '{user_note}' -> {lines}")
            return lines
            
        # Fallback: Náº¿u LLM tráº£ vá» sai
        print(f"âš ï¸ [LLM Split] TÃ¡ch tháº¥t báº¡i (tráº£ vá» {len(lines)}), dÃ¹ng fallback.")
        return [user_note] * num_files 
        
    except Exception as e:
        print(f"âŒ Lá»—i _llm_split_notes: {e}. DÃ¹ng fallback.")
        return [user_note] * num_files
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 4310)
# (THAY THáº¾ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 4310)
# (THAY THáº¾ TOÃ€N Bá»˜ HÃ€M NÃ€Y - KHOáº¢NG DÃ’NG 4310)
@cl.on_message
async def on_message(message: cl.Message):
    """
    (Sá»¬A Lá»–I V95 - HYBRID AGENT + V107 - EDIT NOTE + V109 - MULTI SELECT)
    1. Check for programmatic messages from API
    2. Kiá»ƒm tra multiple user selection
    3. Kiá»ƒm tra xem cÃ³ Ä‘ang edit note khÃ´ng
    4. Xá»­ lÃ½ file upload
    5. Gá»i main_agent
    """
    import json
    import traceback
    import time  # ðŸš€ THÃŠM ÄO LÆ¯á»œNG Tá»”NG THá»œI GIAN
    import requests
    
    # --- ðŸš€ Báº®T Äáº¦U ÄO LÆ¯á»œNG Tá»”NG THá»œI GIAN ðŸš€ ---
    total_start_time = time.time()
    
    try:
        # ----- 0.0) Check for programmatic messages from API -----
        user = cl.user_session.get("user")
        if user:
            user_email = user.identifier
            try:
                # Check API for pending message
                response = requests.post(
                    "http://127.0.0.1:8001/api/get-pending-message",
                    json={"user_email": user_email},
                    timeout=2
                )
                if response.ok:
                    result = response.json()
                    if result.get("success") and result.get("message"):
                        pending_msg = result["message"]
                        logging.info(f"[on_message] Processing programmatic message: {pending_msg['text']}")
                        
                        # Replace message content with programmatic message
                        message.content = pending_msg['text']
            except Exception as e:
                logging.warning(f"[on_message] Could not check pending messages: {e}")
        
        # ----- 0.1) Kiá»ƒm tra MULTIPLE USER SELECTION -----
        pending_selection = cl.user_session.get("pending_multiple_selection")
        if pending_selection:
            # User Ä‘ang trong quÃ¡ trÃ¬nh chá»n nhiá»u user
            user_input = (message.content or "").strip()
            
            # Parse input: "1,3,5" hoáº·c "1, 3, 5"
            try:
                indices = [int(x.strip()) - 1 for x in user_input.split(',')]  # Convert to 0-based
                users = pending_selection["users"]
                
                # Validate indices
                selected_emails = []
                for idx in indices:
                    if 0 <= idx < len(users):
                        selected_emails.append(users[idx]['email'])
                
                if not selected_emails:
                    await cl.Message(content="âŒ KhÃ´ng cÃ³ user nÃ o Ä‘Æ°á»£c chá»n. Vui lÃ²ng nháº­p sá»‘ há»£p lá»‡ (vd: 1,3,5)").send()
                    return
                
                # Store selected emails
                emails_str = ",".join(selected_emails)
                cl.user_session.set("selected_assigned_to", emails_str)
                cl.user_session.set("pending_multiple_selection", None)
                
                # Show confirmation
                names = [users[idx]['name'] for idx in indices if 0 <= idx < len(users)]
                await cl.Message(
                    content=f"âœ… ÄÃ£ chá»n {len(selected_emails)} ngÆ°á»i:\n" + 
                           "\n".join([f"- {name}" for name in names]) +
                           "\n\nBÃ¢y giá» hÃ£y tiáº¿p tá»¥c táº¡o task/nháº¯c nhá»Ÿ..."
                ).send()
                return
                
            except ValueError:
                await cl.Message(content="âŒ Äá»‹nh dáº¡ng khÃ´ng há»£p lá»‡. Vui lÃ²ng nháº­p sá»‘ cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y (vd: 1,3,5)").send()
                return
        
        # ----- 1) Kiá»ƒm tra EDIT NOTE MODE -----
        editing_note_id = cl.user_session.get("editing_note_id")
        if editing_note_id:
            # User Ä‘ang trong quÃ¡ trÃ¬nh edit note
            new_content = (message.content or "").strip()
            if not new_content:
                await cl.Message(content="âŒ Ná»™i dung khÃ´ng Ä‘Æ°á»£c rá»—ng!").send()
                return
            
            # Cáº­p nháº­t ghi chÃº
            vectorstore = cl.user_session.get("vectorstore")
            if vectorstore:
                try:
                    # Láº¥y metadata hiá»‡n táº¡i
                    result = vectorstore.get(ids=[editing_note_id], include=["metadatas"])
                    if result and result["ids"]:
                        metadata = result["metadatas"][0]
                        
                        # Cáº­p nháº­t timestamp
                        metadata["timestamp"] = datetime.now().isoformat()
                        
                        # Update document
                        vectorstore.update_document(
                            document_id=editing_note_id,
                            document=new_content,
                            metadata=metadata
                        )
                        
                        await cl.Message(content=f"âœ… ÄÃ£ cáº­p nháº­t ghi chÃº!\n\n**Ná»™i dung má»›i:**\n```\n{new_content}\n```").send()
                    else:
                        await cl.Message(content=f"âŒ KhÃ´ng tÃ¬m tháº¥y ghi chÃº vá»›i ID: {editing_note_id}").send()
                except Exception as e:
                    await cl.Message(content=f"âŒ Lá»—i khi cáº­p nháº­t: {e}").send()
            
            # Clear editing mode
            cl.user_session.set("editing_note_id", None)
            return
        
        # ----- 0.1) V110.4: Kiá»ƒm tra TOGGLE MODE COMMAND -----
        text = (message.content or "").strip()
        if text == "::toggle_mode::":
            current_mode = cl.user_session.get("mode", "AGENT")
            new_mode = "SELL" if current_mode == "AGENT" else "AGENT"
            cl.user_session.set("mode", new_mode)
            
            if new_mode == "SELL":
                emoji = "ðŸ›ï¸"
                desc = "BÃ¡n hÃ ng (TÃ¬m sáº£n pháº©m, doanh sá»‘, Ä‘Æ¡n hÃ ng)"
            else:
                emoji = "ðŸ¤–"
                desc = "Trá»£ lÃ½ (Ghi chÃº, file, RAG, nháº¯c nhá»Ÿ)"
            
            await cl.Message(content=f"{emoji} **{new_mode}**\n\n{desc}").send()
            return
        
        # ----- 1) Tiá»n xá»­ lÃ½ + V110.5: Kiá»ƒm tra mode phÃ¹ há»£p -----
        user = cl.user_session.get("user")
        if not user:
            await cl.Message(content="âš ï¸ Lá»—i nghiÃªm trá»ng: Máº¥t thÃ´ng tin user. Vui lÃ²ng F5.").send()
            return
        user_id_str = user.identifier
        session_id = cl.user_session.get("session_id")
        if not session_id:
            await cl.Message(content="âš ï¸ Lá»—i nghiÃªm trá»ng: Máº¥t session_id. Vui lÃ²ng F5.").send()
            return
        
        # V110.5: Kiá»ƒm tra náº¿u user Ä‘ang á»Ÿ sai mode
        current_mode = cl.user_session.get("mode", "AGENT")
        
        # PhÃ¡t hiá»‡n query liÃªn quan Ä‘áº¿n sáº£n pháº©m/doanh sá»‘ (cáº§n SELL mode)
        sell_keywords = [
            "sáº£n pháº©m", "sp", "mÃ¡y", "doanh sá»‘", "doanh so", "bÃ¡n", "Ä‘Æ¡n hÃ ng", 
            "don hang", "giÃ¡", "gia", "kho", "tá»“n kho", "ton kho",
            "chart", "biá»ƒu Ä‘á»“", "bieu do", "dashboard"
        ]
        
        # PhÃ¡t hiá»‡n query liÃªn quan Ä‘áº¿n ghi chÃº/file (cáº§n AGENT mode)
        agent_keywords = [
            "ghi chÃº", "ghi chu", "note", "lÆ°u", "luu", "nháº¯c", "nhac", 
            "file", "áº£nh", "anh", "hÃ¬nh", "hinh", "cÃ´ng viá»‡c", "cong viec",
            "task", "reminder", "lá»‹ch", "lich",
            "táº¡o viá»‡c", "tao viec", "táº¡o task", "tao task", "giao cho",
            "xem cÃ´ng viá»‡c", "xem cong viec", "xem task", "xem viá»‡c", "xem viec"
        ]
        
        text_lower = text.lower()
        is_sell_query = any(kw in text_lower for kw in sell_keywords)
        is_agent_query = any(kw in text_lower for kw in agent_keywords)
        
        # Cáº£nh bÃ¡o náº¿u sai mode (chá»‰ khi rÃµ rÃ ng query thuá»™c vá» mode khÃ¡c)
        if current_mode == "AGENT" and is_sell_query and not is_agent_query:
            await cl.Message(
                content="âš ï¸ **Báº¡n Ä‘ang á»Ÿ cháº¿ Ä‘á»™ AGENT**\n\n"
                        "CÃ¢u há»i nÃ y liÃªn quan Ä‘áº¿n **sáº£n pháº©m/doanh sá»‘**.\n"
                        "ðŸ‘‰ Vui lÃ²ng click nÃºt **ðŸ›ï¸ SELL Mode** (bÃªn trÃ¡i) Ä‘á»ƒ chuyá»ƒn sang cháº¿ Ä‘á»™ BÃ¡n hÃ ng."
            ).send()
            return
        
        if current_mode == "SELL" and is_agent_query and not is_sell_query:
            await cl.Message(
                content="âš ï¸ **Báº¡n Ä‘ang á»Ÿ cháº¿ Ä‘á»™ SELL**\n\n"
                        "CÃ¢u há»i nÃ y liÃªn quan Ä‘áº¿n **ghi chÃº/file/cÃ´ng viá»‡c**.\n"
                        "ðŸ‘‰ Vui lÃ²ng click nÃºt **ðŸ¤– AGENT Mode** (bÃªn pháº£i) Ä‘á»ƒ chuyá»ƒn sang cháº¿ Ä‘á»™ Trá»£ lÃ½."
            ).send()
            return

        print(f"[on_message] User={user_id_str} Session={session_id} text={text!r}")
        chat_history = cl.user_session.get("chat_history", []) 
        try:
            global TASK_ACK_STATUS
            user_id_str_esc = cl.user_session.get("user_id_str")
            # 1. ACK escalation (logic cÅ©)
            if user_id_str_esc in ACTIVE_ESCALATIONS:
                if not ACTIVE_ESCALATIONS[user_id_str_esc].get("acked"):
                    ACTIVE_ESCALATIONS[user_id_str_esc]["acked"] = True
                    print(f"[Escalation] ACK dá»«ng leo thang cho USER {user_id_str_esc}")
            
            # 2. ACK táº¥t cáº£ task notifications cá»§a user (logic má»›i)
            user_db_path = os.path.join(BASE_DIR, "user_data", "users.sqlite")
            conn = sqlite3.connect(user_db_path)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT task_id FROM notification_queue 
                WHERE user_email = ? AND sent = 0
            """, (user_id_str_esc,))
            pending_tasks = cursor.fetchall()
            conn.close()
            
            for (task_id,) in pending_tasks:
                ack_key = f"{user_id_str_esc}:{task_id}"
                TASK_ACK_STATUS[ack_key] = True
                print(f"[Task ACK] User {user_id_str_esc} Ä‘Ã£ pháº£n há»“i â†’ Ngá»«ng nháº¯c task #{task_id}")
                
                # Cancel all taskpush jobs for this task
                if SCHEDULER:
                    try:
                        jobs = SCHEDULER.get_jobs()
                        for job in jobs:
                            if f"taskpush-{task_id}" in job.id or f"taskpush-check-{task_id}" in job.id:
                                SCHEDULER.remove_job(job.id)
                                print(f"[Task ACK] ÄÃ£ há»§y job nháº¯c láº¡i: {job.id}")
                    except Exception as e_job:
                        print(f"[Task ACK] Lá»—i khi há»§y jobs: {e_job}")
                
        except Exception as e:
            print(f"[Escalation/Task ACK] Lá»—i khi ack: {e}")

        # ----- 3) LOGIC Xá»¬ LÃ (Má»šI - V95) -----
        ai_output = None
        loading_msg_to_remove = None
        elements = message.elements or []
        vectorstore = cl.user_session.get("vectorstore")
        
        # 3.1. (Má»šI) Xá»¬ LÃ FILE (Náº¾U CÃ“)
        # (Náº¿u cÃ³ file, chÃºng ta váº«n xá»­ lÃ½ riÃªng nhÆ° V79)
        if elements and vectorstore:
            # NHÃNH A: Xá»¬ LÃ FILE/IMAGE (LOGIC CÅ¨ V79 - KHÃ”NG Äá»”I)
            try:
                loading_msg_to_remove = await cl.Message(content=f"â³ Äang xá»­ lÃ½ {len(elements)} file/áº£nh...").send()
                llm = cl.user_session.get("llm_logic")
                if not llm:
                    ai_output = "âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y LLM (llm_logic) khi lÆ°u file."
                else:
                    
                    fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                    saved_files_summary_lines = []
                    num_files = len(elements)
                    
                    notes_for_files = []
                    keys_for_files = []
                    labels_for_files = []
                    clean_names_for_files = []
                    
                    album_match = re.match(r"^(.*?)\s+(vÃ o má»¥c|vÃ o)\s+(.*?)\s*$", text, re.IGNORECASE | re.DOTALL)
                    
                    existing_keys = []
                    for d in fact_dict.values():
                        if isinstance(d, dict):
                            existing_keys.append(d.get('key', 'general'))
                        elif isinstance(d, str):
                            existing_keys.append(d)
                    existing_keys = list(set(existing_keys))
                    
                    if album_match:
                        # --- NHÃNH A.1: CHáº¾ Äá»˜ ALBUM (Giá»¯ nguyÃªn Sá»­a lá»—i 78) ---
                        print(f"âœ… [Album Mode] PhÃ¡t hiá»‡n 'vÃ o má»¥c'. Äang gá»i LLM phÃ¢n tÃ­ch: '{text}'")
                        album_prompt = f"""
Báº¡n lÃ  má»™t trá»£ lÃ½ phÃ¢n tÃ­ch. CÃ¢u lá»‡nh cá»§a ngÆ°á»i dÃ¹ng cÃ³ 2 pháº§n: (A) TÃªn/ghi chÃº cá»§a file, vÃ  (B) Danh má»¥c muá»‘n lÆ°u vÃ o.
CÃ¢u lá»‡nh: "{text}"
VÃ­ dá»¥ 1:
CÃ¢u lá»‡nh: "lÆ°u ds 2022 vÃ o cong viec cua toi"
Output:
Doanh sá»‘ 2022 | cong_viec | CÃ´ng Viá»‡c
VÃ­ dá»¥ 2:
CÃ¢u lá»‡nh: "anh cccd mt vÃ o thong tin ca nhan"
Output:
áº¢nh CCCD máº·t trÆ°á»›c | thong_tin_ca_nhan | ThÃ´ng Tin CÃ¡ NhÃ¢n
Nhiá»‡m vá»¥: Tráº£ vá» 3 pháº§n (TÃªn File ÄÃ£ Má»Ÿ Rá»™ng | fact_key | fact_label).
KHÃ”NG giáº£i thÃ­ch. Chá»‰ tráº£ vá» 1 dÃ²ng theo Ä‘á»‹nh dáº¡ng `Name | Key | Label`.
Output:
"""
                        resp = await llm.ainvoke(album_prompt)
                        raw_output = resp.content.strip().strip("`'\"")
                        summary_name = "File Ä‘Ã£ lÆ°u"
                        forced_key = "general"
                        forced_label = "General"
                        
                        if "|" in raw_output:
                            parts = raw_output.split("|")
                            if len(parts) >= 3:
                                summary_name = parts[0].strip() or summary_name
                                forced_key = parts[1].strip() or forced_key
                                forced_label = parts[2].strip() or forced_label

                        print(f"âœ… [Album Mode] LLM Ä‘Ã£ phÃ¢n tÃ­ch: Key='{forced_key}' | Label='{forced_label}'")
                        try:
                            key_name_raw = album_match.group(3).strip()
                            note_part_raw = album_match.group(1).strip()
                            fact_dict[text.strip().lower()] = {"key": forced_key, "label": forced_label}
                            fact_dict[key_name_raw.strip().lower()] = {"key": forced_key, "label": forced_label}
                            fact_dict[note_part_raw.strip().lower()] = {"key": forced_key, "label": forced_label}
                            print(f"[Album Mode] ÄÃ£ cáº­p nháº­t cache (3 keys) cho Key: '{forced_key}'")
                        except Exception: 
                            fact_dict[text.strip().lower()] = {"key": forced_key, "label": forced_label}
                            print(f"[Album Mode] ÄÃ£ cáº­p nháº­t cache (1 key) cho Key: '{forced_key}'")

                        keys_for_files = [forced_key] * num_files
                        labels_for_files = [forced_label] * num_files
                        notes_for_files = [text] * num_files 
                        note_part_to_split = album_match.group(1).strip()
                        
                        # (Sá»¬A Lá»–I 103) KIá»‚M TRA xem ghi chÃº cÃ³ dáº¥u hiá»‡u LIá»†T KÃŠ nhiá»u má»¥c khÃ´ng
                        # Chá»‰ tÃ¡ch tÃªn náº¿u cÃ³: dáº¥u pháº©y, "vÃ ", "with", "vÃ ", sá»‘ thá»© tá»±, etc
                        split_indicators = [",", " vÃ  ", " va ", " with ", " + ", "1.", "2.", "3.", "- "]
                        should_split_names = any(indicator in note_part_to_split.lower() for indicator in split_indicators)
                        
                        if should_split_names and num_files > 1:
                            # CÃ“ dáº¥u hiá»‡u liá»‡t kÃª â†’ TÃ¡ch tÃªn riÃªng cho tá»«ng file
                            print(f"âœ… [Album Mode] (Sá»­a lá»—i 103) PhÃ¡t hiá»‡n dáº¥u hiá»‡u liá»‡t kÃª. Äang tÃ¡ch tÃªn tá»«: '{note_part_to_split}'")
                            clean_names_for_files = await _llm_split_notes(llm, note_part_to_split, num_files)
                            
                            if len(clean_names_for_files) != num_files:
                                clean_names_for_files = [f"{summary_name} ({i+1})" for i in range(num_files)]
                                print(f"âš ï¸ [Album Mode] (Sá»­a lá»—i 103) TÃ¡ch tÃªn tháº¥t báº¡i, dÃ¹ng tÃªn chung cÃ³ sá»‘: '{summary_name}'")
                        else:
                            # KHÃ”NG cÃ³ dáº¥u hiá»‡u â†’ DÃ¹ng CHUNG 1 tÃªn cho táº¥t cáº£ file
                            print(f"â„¹ï¸ [Album Mode] (Sá»­a lá»—i 104) KHÃ”NG phÃ¡t hiá»‡n dáº¥u hiá»‡u liá»‡t kÃª. Äang chuáº©n hÃ³a tÃªn: '{note_part_to_split}'")
                            
                            # Gá»i LLM Ä‘á»ƒ chuáº©n hÃ³a tÃªn file (tiáº¿ng Viá»‡t cÃ³ dáº¥u)
                            normalized_name = await _llm_normalize_filename(llm, note_part_to_split)
                            
                            if num_files == 1:
                                clean_names_for_files = [normalized_name]
                            else:
                                # Nhiá»u file cÃ¹ng tÃªn â†’ thÃªm sá»‘ thá»© tá»±
                                clean_names_for_files = [f"{normalized_name} ({i+1})" for i in range(num_files)]

                    else:
                        # --- NHÃNH A.2: CHáº¾ Äá»˜ SMART (Sá»¬A Lá»–I 79, 105) ---
                        print(f"[Smart Mode] (Sá»­a lá»—i 105) KhÃ´ng phÃ¡t hiá»‡n 'vÃ o má»¥c'. Äang gá»i Batch Split vá»›i fact_map...")
                        batch_results = []
                        if text:
                            # Sá»¬A Lá»–I 105: Truyá»n fact_dict vÃ o Ä‘á»ƒ GPT Æ°u tiÃªn dÃ¹ng fact_key cÃ³ sáºµn
                            batch_results = await _llm_batch_split_classify(llm, text, num_files, fact_dict)
                        
                        if batch_results:
                            print("âœ… [Smart Mode] (Sá»­a lá»—i 79) Batch Split thÃ nh cÃ´ng.")
                            for res in batch_results:
                                clean_names_for_files.append(res["name"])
                                keys_for_files.append(res["key"])
                                labels_for_files.append(res["label"])
                                notes_for_files.append(text)
                                fact_dict[res["name"].strip().lower()] = {"key": res["key"], "label": res["label"]}
                        else:
                            print("âš ï¸ [Smart Mode] (Sá»­a lá»—i 79) Batch Split tháº¥t báº¡i. Quay vá» logic Fallback (N+1 call).")
                            if text and num_files > 0:
                                notes_for_files = await _llm_split_notes(llm, text, num_files)
                                clean_names_for_files = notes_for_files
                            else:
                                notes_for_files = [os.path.splitext(el.name)[0].replace("-", " ").replace("_", " ") for el in elements]
                                clean_names_for_files = notes_for_files
                            
                            labels_for_files = [] 
                            for temp_note in notes_for_files:
                                temp_note_clean = temp_note.strip().lower()
                                cached_data = fact_dict.get(temp_note_clean)
                                fact_key, fact_label = None, None
                                if isinstance(cached_data, dict):
                                    fact_key = cached_data.get("key"); fact_label = cached_data.get("label")
                                elif isinstance(cached_data, str):
                                    fact_key = cached_data
                                if not fact_key or not fact_label:
                                    fact_key, fact_label, _ = await call_llm_to_classify(llm, temp_note, existing_keys) 
                                    fact_dict[temp_note_clean] = {"key": fact_key, "label": fact_label} 
                                keys_for_files.append(fact_key)
                                labels_for_files.append(fact_label) 
                    
                    # BÆ¯á»šC B: Láº¶P QUA Tá»ªNG FILE (LOGIC V85)
                    for i, (el, user_note_for_file, fact_key_for_file, fact_label_for_file, clean_name_for_file) in enumerate(zip(elements, notes_for_files, keys_for_files, labels_for_files, clean_names_for_files)): 
                        # (THAY THáº¾ KHá»I LOGIC NÃ€Y - KHOáº¢NG DÃ’NG 4468 TRONG on_message)
                        try:
                            display_name = clean_name_for_file
                            if (not text) and (not clean_name_for_file) and num_files > 1:
                                display_name = f"{el.name} ({i+1})"
                            
                            # --- ðŸš€ Báº®T Äáº¦U Sá»¬A Lá»–I V97 (FIX BOOKMARK) ðŸš€ ---
                            
                            # BÆ¯á»šC C.1: KIá»‚M TRA Ã Äá»ŠNH (Äá»ŒC/LÆ¯U)
                            user_intent_text = text.lower()
                            keywords_for_chunking = ["Ä‘á»c", "doc", "phan tich", "index", "noi dung", "chunk"]
                            
                            # (Má»šI) Máº·c Ä‘á»‹nh lÃ  KHÃ”NG chunk
                            should_chunk_file = False
                            
                            # (Má»šI) Chá»‰ chunk náº¿u GHI CHÃš Gá»C cÃ³ tá»« khÃ³a
                            if any(keyword in user_intent_text for keyword in keywords_for_chunking):
                                should_chunk_file = True
                            
                            # (Má»šI - V97) KIá»‚M TRA LOáº I FILE
                            simple_type = _get_simple_file_type(el.mime, el.path)

                            # BÆ¯á»šC C.2: CHá»ŒN HÃ€M PHÃ™ Há»¢P
                            
                            if simple_type == "image":
                                # (1) LÆ¯U áº¢NH (KhÃ´ng Ä‘á»•i)
                                _, name = await asyncio.to_thread(
                                    _save_image_and_note, 
                                    vectorstore, 
                                    el.path, 
                                    user_note_for_file, # user_text (note=)
                                    display_name,       # original_name (name=)
                                    fact_key_for_file,
                                    fact_label_for_file 
                                )
                                saved_files_summary_lines.append(f"âœ… ÄÃ£ xá»­ lÃ½ áº£nh: **{name}** (Ghi chÃº: '{user_note_for_file}' | Label: {fact_label_for_file})")
                            
                            # (Sá»¬A Lá»–I V97) THÃŠM 'simple_type != "text"'
                            elif should_chunk_file and simple_type != "text":
                                # (2) LÆ¯U + Äá»ŒC FILE (Logic cÅ© - DÃ nh cho file nhá»)
                                print(f"â„¹ï¸ [Chunker V97] PhÃ¡t hiá»‡n tá»« khÃ³a '{user_intent_text}'. Äang gá»i _load_and_process_document...")
                                chunks, name = await asyncio.to_thread(
                                    _load_and_process_document, 
                                    vectorstore, 
                                    el.path, 
                                    display_name,       # original_name (name=)
                                    el.mime, 
                                    user_note_for_file, # user_note (ghi chÃº)
                                    fact_key_for_file,
                                    fact_label_for_file
                                )
                                if chunks > 0:
                                    saved_files_summary_lines.append(f"âœ… ÄÃ£ Xá»¬ LÃ & Äá»ŒC file: **{name}** ({chunks} chunks | Label: {fact_label_for_file})")
                                else:
                                    # (TrÆ°á»ng há»£p nÃ y _load_and_process_document tá»± gá»i _save_file_and_note)
                                    saved_files_summary_lines.append(f"âœ… ÄÃ£ LÆ¯U (nhÆ°ng khÃ´ng Ä‘á»c Ä‘Æ°á»£c): **{name}** (Label: {fact_label_for_file})")
                            
                            else:
                                # (3) (Má»šI) CHá»ˆ LÆ¯U FILE (Bookmark)
                                # (Hoáº·c náº¿u lÃ  file .txt nhÆ°ng khÃ´ng cÃ³ tá»« khÃ³a 'Ä‘á»c')
                                if simple_type == "text" and not should_chunk_file:
                                    print(f"â„¹ï¸ [Chunker V97] File .txt nhÆ°ng KHÃ”NG cÃ³ tá»« khÃ³a 'Ä‘á»c'. Chá»‰ lÆ°u Bookmark...")
                                else:
                                    print(f"â„¹ï¸ [Chunker V97] KHÃ”NG phÃ¡t hiá»‡n tá»« khÃ³a. Chá»‰ gá»i _save_file_and_note (Bookmark)...")
                                
                                _, name = await asyncio.to_thread(
                                    _save_file_and_note,
                                    vectorstore,
                                    el.path,
                                    display_name,
                                    user_note_for_file,
                                    fact_key_for_file,
                                    fact_label_for_file,
                                    simple_type
                                )
                                saved_files_summary_lines.append(f"âœ… ÄÃ£ LÆ¯U (Bookmark): **{name}** (Ghi chÃº: '{user_note_for_file}' | Label: {fact_label_for_file})")

                            # --- ðŸš€ Káº¾T THÃšC Sá»¬A Lá»–I V97 ðŸš€ ---
                                    
                        except Exception as e_file:
                            saved_files_summary_lines.append(f"âŒ Lá»—i xá»­ lÃ½ file {getattr(el,'name','?')}: {e_file}")

                    # BÆ¯á»šC E: LÆ¯U CACHE (1 Láº¦N)
                    await asyncio.to_thread(save_user_fact_dict, user_id_str, fact_dict) 
                    ai_output = (
                        f"**Káº¿t quáº£ xá»­ lÃ½ file:**\n\n"
                        + "\n".join(saved_files_summary_lines)
                    )

            except Exception as e_branch_a:
                ai_output = f"âŒ Lá»—i nghiÃªm trá»ng khi xá»­ lÃ½ file: {e_branch_a}"
                traceback.print_exc()
        
        else:
            # NHÃNH B: Xá»¬ LÃ TEXT (LOGIC Má»šI - V95)
            try:
                loading_msg_to_remove = await cl.Message(
                    content="â³ Äang thá»±c hiá»‡n yÃªu cáº§u cá»§a báº¡n..."
                ).send()
                
                # 1. Láº¥y Agent duy nháº¥t
                main_agent = cl.user_session.get("main_agent")
                if not main_agent:
                    ai_output = "âŒ Lá»—i: Máº¥t Main Agent (V95). Vui lÃ²ng F5."
                else:
                    print(f"[Agent V95] B1: Äang gá»i Main Agent (1 Call) cho: '{text}'")
                    
                    # --- ðŸš€ ÄO LÆ¯á»œNG AGENT EXECUTION ðŸš€ ---
                    agent_start_time = time.time()
                    
                    # 2. Gá»i Agent
                    payload = {"input": text}
                    result = await main_agent.ainvoke(payload)
                    
                    agent_execution_time = time.time() - agent_start_time
                    print(f"[Agent V95] â±ï¸ Agent execution time: {agent_execution_time:.3f}s")
                    
                    # 3. Láº¥y káº¿t quáº£
                    steps = result.get("intermediate_steps") or []
                    if steps and isinstance(steps[-1], tuple) and len(steps[-1]) > 1:
                        obs = steps[-1][1]
                        ai_output = obs.strip() if isinstance(obs, str) and obs.strip() else str(obs)
                    else:
                        ai_output = result.get("output", "âš ï¸ KhÃ´ng cÃ³ pháº£n há»“i (output rá»—ng).")
            
            except Exception as e_branch_b:
                ai_output = f"âŒ Lá»—i gá»i agent (V95): {e_branch_b}"
            # --- Káº¾T THÃšC Xá»¬ LÃ TEXT ---

        # ----- 4) TRáº¢ Lá»œI & LÆ¯U (KhÃ´ng Ä‘á»•i) -----
        if loading_msg_to_remove:
            await loading_msg_to_remove.remove()
        if ai_output is None:
            ai_output = "âš ï¸ Lá»—i: Bot khÃ´ng táº¡o ra pháº£n há»“i (ai_output is None)."

        # === LOGIC CAROUSEL (KhÃ´ng Ä‘á»•i) ===
        if ai_output.startswith("<CAROUSEL_PRODUCTS>") and ai_output.endswith("</CAROUSEL_PRODUCTS>"):
            try:
                json_string = ai_output.removeprefix("<CAROUSEL_PRODUCTS>").removesuffix("</CAROUSEL_PRODUCTS>")
                data = json.loads(json_string)
                norm_products = data.get("products", []) 
                search_text_from_tool = data.get("search_text_vn", text) 

                if not norm_products:
                    raise ValueError("KhÃ´ng tÃ¬m tháº¥y 'products' trong JSON carousel")
                
                title = f"DÆ°á»›i Ä‘Ã¢y lÃ  {len(norm_products)} sáº£n pháº©m khá»›p vá»›i '{search_text_from_tool}':"

                el = cl.CustomElement(
                    name="ProductGrid",
                    props={"title": title, "products": norm_products},
                    display="inline",
                )
                await cl.Message(content="", elements=[el]).send()
                ai_output = f"[ProductGrid] ÄÃ£ hiá»ƒn thá»‹ {len(norm_products)} sáº£n pháº©m cho '{search_text_from_tool}'"

            except Exception as e_carousel:
                print(f"âŒ Lá»—i render Carousel: {e_carousel}")
                traceback.print_exc()
                await cl.Message(content=f"Lá»—i hiá»ƒn thá»‹: {e_carousel}\n\nDá»¯ liá»‡u thÃ´: {ai_output[:500]}...").send()

        elif ai_output.startswith("\n<iframe") and ai_output.endswith("</iframe>\n"):
            await cl.Message(content=ai_output, language="html").send()

        else:
            await cl.Message(content=ai_output).send()

        # LÆ°u history
        chat_history.append({"role": "user", "content": text})
        chat_history.append({"role": "assistant", "content": ai_output})
        cl.user_session.set("chat_history", chat_history)
        await asyncio.to_thread(save_chat_history, user_id_str, session_id, chat_history)

    except Exception as e_main:
        await cl.Message(content=f"âš ï¸ Lá»—i khÃ´ng mong muá»‘n (main): {e_main}").send()
        import traceback
        traceback.print_exc()
    finally:
        # --- ðŸš€ Káº¾T THÃšC ÄO LÆ¯á»œNG Tá»”NG THá»œI GIAN ðŸš€ ---
        total_elapsed = time.time() - total_start_time
        print(f"\n{'='*60}")
        print(f"[ON_MESSAGE TOTAL] â±ï¸ Tá»”NG THá»œI GIAN Xá»¬ LÃ MESSAGE")
        print(f"{'='*60}")
        print(f"  User message: '{message.content[:50] if message.content else '(empty)'}...'")
        print(f"  TOTAL TIME (User gá»­i â†’ Bot tráº£ lá»i): {total_elapsed:.3f}s")
        print(f"{'='*60}\n")

# (HÃ m @cl.action_callback("play_video") vÃ  cÃ¡c hÃ m khÃ¡c giá»¯ nguyÃªn...)
@cl.action_callback("play_video")
async def on_play_video(action: cl.Action):
    """
    Khi ngÆ°á»i dÃ¹ng báº¥m nÃºt 'â–¶ PhÃ¡t video â€“ {item_code}',
    ta phÃ¡t Ä‘Ãºng video cá»§a sáº£n pháº©m tÆ°Æ¡ng á»©ng.
    """
    try:
        idx = int(action.value)
        items = cl.user_session.get("last_search_items") or []
        if idx < 0 or idx >= len(items):
            await cl.Message(content="âš ï¸ KhÃ´ng tÃ¬m tháº¥y sáº£n pháº©m Ä‘á»ƒ phÃ¡t video.").send()
            return

        it = items[idx]
        vurl = _to_video_url(it.get("video"))
        if not vurl:
            await cl.Message(content="âš ï¸ Sáº£n pháº©m nÃ y chÆ°a cÃ³ video há»£p lá»‡.").send()
            return

        await cl.Message(
            content=f"Video: **{it.get('item_name','')}**",
            elements=[ClVideo(name="Video", url=vurl, display="inline")],
        ).send()

        await action.remove()  # áº©n nÃºt vá»«a báº¥m (tÃ¹y thÃ­ch)

    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i phÃ¡t video: {e}").send()        
        
@cl.on_chat_end
async def on_chat_end():
    session_id = cl.user_session.get("chainlit_internal_id", "unknown")
    try:
        task = cl.user_session.get("poller_task")
        if task:
            task.cancel()
            await asyncio.sleep(0.1) 
            print(f"[Session] ÄÃ£ há»§y task 'ThuÃª bao' cho {session_id}") 
    except Exception as e:
        print(f"[Session] Lá»—i khi on_chat_end: {e}")

# =========================================================
# ðŸ’¬ Action Callbacks (UI)
# =========================================================
@cl.action_callback("toggle_mode")
async def on_toggle_mode(action: cl.Action):
    """
    (V110.3) Chuyá»ƒn Ä‘á»•i trá»±c tiáº¿p giá»¯a AGENT mode vÃ  SELL mode.
    Gá»­i thÃ´ng bÃ¡o cho frontend Ä‘á»ƒ cáº­p nháº­t nÃºt.
    """
    current_mode = cl.user_session.get("mode", "AGENT")
    new_mode = "SELL" if current_mode == "AGENT" else "AGENT"
    cl.user_session.set("mode", new_mode)
    
    if new_mode == "SELL":
        emoji = "ðŸ›ï¸"
        desc = "BÃ¡n hÃ ng (TÃ¬m sáº£n pháº©m, doanh sá»‘, Ä‘Æ¡n hÃ ng)"
    else:
        emoji = "ðŸ¤–"
        desc = "Trá»£ lÃ½ (Ghi chÃº, file, RAG, nháº¯c nhá»Ÿ)"
    
    # Gá»­i thÃ´ng bÃ¡o
    await cl.Message(
        content=f"{emoji} **ÄÃ£ chuyá»ƒn sang mode: {new_mode}**\n\n{desc}"
    ).send()

# =========================================================
# ACTION CALLBACKS: USER SELECTION
# =========================================================

@cl.action_callback("select_user")
async def on_select_user(action: cl.Action):
    """Handle single user selection."""
    try:
        email = action.payload.get("email")
        context = action.payload.get("context", "task")
        
        if not email:
            await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y email").send()
            return
        
        # Handle filter context (for xem_cong_viec_cua tool)
        if context == "filter":
            cl.user_session.set("selected_filter_user", email)
            await cl.Message(content=f"âœ… ÄÃ£ chá»n: **{email}**\n\nâ³ Äang táº£i cÃ´ng viá»‡c...").send()
            
            # Get current user email
            user_email = cl.user_session.get("user_email")
            
            # Re-trigger xem_cong_viec_cua with selected email
            import task_manager as tm
            
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=None,
                assigned_to=email,
                status=None
            )
            
            # Filter: only tasks created by current user
            filtered_tasks = [
                task for task in tasks 
                if task.get('assigned_by') == user_email
            ]
            
            if not filtered_tasks:
                target_name = email.split('@')[0]
                await cl.Message(content=f"ðŸ“­ Báº¡n chÆ°a giao cÃ´ng viá»‡c nÃ o cho {target_name}").send()
                return
            
            # Get user names
            all_users = await asyncio.to_thread(tm.get_all_users)
            user_name_map = {u['email']: u.get('name') or u['email'].split('@')[0] for u in all_users}
            
            # Build task data with names
            task_data = []
            for task in filtered_tasks:
                tags_list = task.get('tags', [])
                if isinstance(tags_list, str):
                    import json
                    try:
                        tags_list = json.loads(tags_list)
                    except:
                        tags_list = []
                
                assigned_to_email = task.get('assigned_to', '')
                assigned_by_email = task.get('assigned_by', '')
                
                # Format datetime to string
                due_date = task.get('due_date')
                if due_date and hasattr(due_date, 'strftime'):
                    due_date = due_date.strftime('%d/%m/%Y %H:%M')
                elif due_date:
                    due_date = str(due_date)
                
                # Get acknowledgments for this task
                task_id = task['id']
                acknowledgments = []
                try:
                    acks = await asyncio.to_thread(tm.get_task_acknowledgments, task_id)
                    acknowledgments = acks if acks else []
                except Exception as e:
                    print(f"[Task Filter Callback] Error fetching acks for task {task_id}: {e}")
                
                task_data.append({
                    "id": task['id'],
                    "title": task['title'],
                    "description": task.get('description', ''),
                    "due_date": due_date,
                    "priority": task.get('priority', 'medium'),
                    "tags": tags_list,
                    "is_completed": task.get('is_completed', False),
                    "recurrence_rule": task.get('recurrence_rule', ''),
                    "assigned_to": assigned_to_email,
                    "assigned_to_name": user_name_map.get(assigned_to_email, assigned_to_email.split('@')[0] if assigned_to_email else ''),
                    "assigned_by": assigned_by_email,
                    "assigned_by_name": user_name_map.get(assigned_by_email, assigned_by_email.split('@')[0] if assigned_by_email else ''),
                    "user_email": user_email,
                    "acknowledgments": acknowledgments
                })
            
            # Send CustomElement
            target_name = user_name_map.get(email, email.split('@')[0])
            await cl.Message(
                content=f"ðŸ“‹ **CÃ´ng viá»‡c báº¡n giao cho {target_name}** ({len(task_data)} tasks)",
                elements=[
                    cl.CustomElement(
                        name="TaskGrid",
                        props={
                            "title": f"CÃ´ng viá»‡c giao cho {target_name}",
                            "tasks": task_data,
                            "stats": {}
                        }
                    )
                ]
            ).send()
            return
        
        # Store selected email in session (for task creation)
        cl.user_session.set("selected_assigned_to", email)
        cl.user_session.set("last_assigned_user", email)  # Nhá»› user nÃ y cho láº§n táº¡o task tiáº¿p theo
        
        # Kiá»ƒm tra xem cÃ³ pending task creation khÃ´ng
        pending_task = cl.user_session.get("pending_task_creation")
        if pending_task and context == "task":
            await cl.Message(content=f"âœ… ÄÃ£ chá»n: **{email}**\n\nâ³ Äang táº¡o task...").send()
            
            # Clear pending task
            cl.user_session.set("pending_task_creation", None)
            
            # Kiá»ƒm tra tool nÃ o Ä‘ang pending
            tool_name = pending_task.get("tool", "tao_cong_viec")
            
            if tool_name == "dat_lich_cong_viec":
                # Xá»­ lÃ½ cho dat_lich_cong_viec
                try:
                    import task_manager as tm
                    
                    user_id_str = cl.user_session.get("user_id_str")
                    internal_session_id = cl.user_session.get("chainlit_internal_id")
                    vectorstore = cl.user_session.get("vectorstore")
                    llm = cl.user_session.get("llm_logic")
                    
                    if not user_id_str or not llm:
                        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin session").send()
                        return
                    
                    ensure_scheduler()
                    if not SCHEDULER:
                        await cl.Message(content="âŒ Lá»–I NGHIÃŠM TRá»ŒNG: Scheduler khÃ´ng thá»ƒ khá»Ÿi Ä‘á»™ng.").send()
                        return
                    
                    task_text = pending_task["noi_dung"].strip()
                    thoi_gian = pending_task["thoi_gian"]
                    mo_ta = pending_task.get("mo_ta")
                    repeat_until_completed_min = pending_task.get("repeat_until_completed_min")
                    
                    # Parse time
                    dt_when = None
                    recurrence_rule = None
                    trigger = None
                    job_id_suffix = f"{internal_session_id}-{uuid.uuid4().hex[:6]}"
                    
                    cron = detect_cron_schedule(thoi_gian)
                    if cron:
                        recurrence_rule = f"cron:{cron['type']}:{thoi_gian}"
                        trigger = cron["trigger"]
                        if repeat_until_completed_min:
                            await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng thá»ƒ dÃ¹ng láº·p láº¡i cron CÃ™NG LÃšC vá»›i nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt.").send()
                            return
                        temp_job = SCHEDULER.add_job(_do_push, trigger=trigger, id=f"temp-{job_id_suffix}")
                        dt_when = temp_job.next_run_time
                        SCHEDULER.remove_job(temp_job.id)
                    
                    repeat_sec = parse_repeat_to_seconds(thoi_gian)
                    if not dt_when and repeat_sec > 0:
                        recurrence_rule = f"interval:{repeat_sec}s"
                        trigger = IntervalTrigger(seconds=repeat_sec, timezone=VN_TZ)
                        dt_when = datetime.now(VN_TZ) + timedelta(seconds=repeat_sec)
                        if repeat_until_completed_min:
                            await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng thá»ƒ dÃ¹ng láº·p láº¡i interval CÃ™NG LÃšC vá»›i nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt.").send()
                            return
                    
                    if not dt_when:
                        recurrence_rule = "once"
                        dt_when = await parse_when_to_dt(thoi_gian)
                        trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)
                    
                    if not dt_when or not trigger:
                        await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng thá»ƒ phÃ¢n tÃ­ch thá»i gian '{thoi_gian}'").send()
                        return
                    
                    # Create task
                    task_id = await asyncio.to_thread(
                        tm.create_task,
                        user_email=user_id_str,
                        title=task_text,
                        description=mo_ta,
                        due_date=dt_when,
                        recurrence_rule=recurrence_rule,
                        assigned_to=email,
                        assigned_by=user_id_str
                    )
                    
                    if not task_id:
                        await cl.Message(content="âŒ KhÃ´ng táº¡o Ä‘Æ°á»£c task").send()
                        return
                    
                    job_id = f"taskpush-{task_id}-{job_id_suffix}"
                    SCHEDULER.add_job(
                        _push_task_notification,
                        trigger=trigger,
                        id=job_id,
                        args=[internal_session_id, task_text, task_id, repeat_until_completed_min],
                        replace_existing=False,
                        misfire_grace_time=60
                    )
                    
                    # Send notification
                    try:
                        import sys
                        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                        from api_server import send_assignment_notification
                        
                        await asyncio.to_thread(
                            send_assignment_notification,
                            task_id=task_id,
                            task_title=task_text,
                            task_description=mo_ta,
                            assigned_emails=email,
                            assigned_by_email=user_id_str
                        )
                    except Exception as e:
                        print(f"[Task Create] Lá»—i gá»­i notification: {e}")
                    
                    # Save FACT
                    try:
                        facts_list = await _extract_fact_from_llm(llm, task_text)
                        if facts_list and vectorstore:
                            texts_to_save = [task_text] + facts_list
                            await asyncio.to_thread(vectorstore.add_texts, texts_to_save)
                    except Exception as e_fact:
                        print(f"âš ï¸ Lá»—i khi lÆ°u FACT: {e_fact}")
                    
                    # Display confirmation
                    msg = f"âœ… **ÄÃ£ táº¡o cÃ´ng viá»‡c #{task_id}**\n\n"
                    msg += f"ðŸ“‹ **{task_text}**\n"
                    msg += f"â° Háº¡n: {dt_when.strftime('%d/%m/%Y %H:%M')}\n"
                    msg += f"ðŸ‘¥ Giao cho: {email}"
                    if repeat_until_completed_min:
                        msg += f"\nðŸ” Sáº½ nháº¯c láº¡i má»—i {repeat_until_completed_min} phÃºt náº¿u chÆ°a hoÃ n thÃ nh"
                    
                    await cl.Message(content=msg).send()
                    
                    # Clear selected_assigned_to sau khi táº¡o xong
                    cl.user_session.set("selected_assigned_to", None)
                    print(f"[Task Create] ÄÃ£ clear selected_assigned_to sau khi táº¡o task #{task_id}")
                    
                except Exception as e:
                    await cl.Message(content=f"âŒ Lá»—i khi táº¡o task: {e}").send()
                    import traceback
                    traceback.print_exc()
            
            else:
                # Xá»­ lÃ½ cho tao_cong_viec (logic cÅ©)
                try:
                    import task_manager as tm
                    
                    user_email = cl.user_session.get("user_email")
                    llm = cl.user_session.get("llm_logic")
                    
                    if not user_email or not llm:
                        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y thÃ´ng tin session").send()
                        return
                    
                    # Parse due date
                    due_datetime = await parse_when_to_dt(pending_task["due_date"])
                    
                    # Auto-extract tags
                    tags_list = []
                    if pending_task["tags"]:
                        tags_list = [t.strip() for t in pending_task["tags"].split(',') if t.strip()]
                    else:
                        try:
                            extract_prompt = f"""
PhÃ¢n tÃ­ch tiÃªu Ä‘á» cÃ´ng viá»‡c sau vÃ  xÃ¡c Ä‘á»‹nh DANH Má»¤C (category) chÃ­nh cá»§a nÃ³.
Chá»‰ tráº£ vá» 1-3 tag ngáº¯n gá»n Ä‘á»ƒ PHÃ‚N LOáº I cÃ´ng viá»‡c, KHÃ”NG pháº£i tá»« khÃ³a chi tiáº¿t.

CÃ¡c danh má»¥c gá»£i Ã½:
- CÃ¡ nhÃ¢n (personal): viá»‡c cÃ¡ nhÃ¢n, sá»©c khá»e, há»c táº­p
- Gia Ä‘Ã¬nh (family): con cÃ¡i, bá»‘ máº¹, há» hÃ ng
- CÃ´ng viá»‡c (work): dá»± Ã¡n, há»p, bÃ¡o cÃ¡o, deadline
- KhÃ¡ch hÃ ng (customer): há»p khÃ¡ch, gáº·p Ä‘á»‘i tÃ¡c
- TÃ i chÃ­nh (finance): thanh toÃ¡n, hÃ³a Ä‘Æ¡n, ngÃ¢n hÃ ng
- Mua sáº¯m (shopping): Ä‘i chá»£, mua Ä‘á»“
- Sá»± kiá»‡n (event): sinh nháº­t, lá»… há»™i, tiá»‡c

TiÃªu Ä‘á»: {pending_task["title"]}

Chá»‰ tráº£ vá» cÃ¡c tag (1-3 tag), cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y:"""
                            llm_response = await llm.ainvoke(extract_prompt)
                            tags_text = llm_response.content.strip()
                            tags_list = [t.strip() for t in tags_text.split(',') if t.strip()][:3]
                        except Exception as e:
                            print(f"[Auto-Tags] Failed: {e}")
                            tags_list = []
                    
                    # Create task
                    task_id = await asyncio.to_thread(
                        tm.create_task,
                        user_email=user_email,
                        title=pending_task["title"],
                        description=pending_task["description"] or None,
                        due_date=due_datetime,
                        priority=pending_task["priority"].lower(),
                        tags=tags_list,
                        assigned_to=email,
                        assigned_by=user_email
                    )
                    
                    # Send notification
                    if task_id:
                        try:
                            import sys
                            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                            from api_server import send_assignment_notification
                            
                            await asyncio.to_thread(
                                send_assignment_notification,
                                task_id=task_id,
                                task_title=pending_task["title"],
                                task_description=pending_task["description"],
                                assigned_emails=email,
                                assigned_by_email=user_email
                            )
                        except Exception as e:
                            print(f"[Task Create] Lá»—i gá»­i notification: {e}")
                        
                        # Display confirmation
                        await cl.Message(
                            content=f"âœ… **ÄÃ£ táº¡o cÃ´ng viá»‡c #{task_id}**\n\n"
                                   f"ðŸ“‹ **{pending_task['title']}**\n"
                                   f"â° Háº¡n: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                                   f"ðŸŽ¯ Priority: {pending_task['priority'].upper()}\n"
                                   f"ðŸ·ï¸ Tags: {', '.join(tags_list) if tags_list else 'None'}\n"
                                   f"ðŸ‘¥ Giao cho: {email}"
                        ).send()
                        
                        # Clear selected_assigned_to sau khi táº¡o xong
                        cl.user_session.set("selected_assigned_to", None)
                        print(f"[Task Create] ÄÃ£ clear selected_assigned_to sau khi táº¡o task #{task_id}")
                    else:
                        await cl.Message(content="âŒ KhÃ´ng táº¡o Ä‘Æ°á»£c task").send()
                        
                except Exception as e:
                    await cl.Message(content=f"âŒ Lá»—i khi táº¡o task: {e}").send()
                    import traceback
                    traceback.print_exc()
        else:
            await cl.Message(content=f"âœ… ÄÃ£ chá»n: **{email}**\n\nBÃ¢y giá» hÃ£y tiáº¿p tá»¥c táº¡o {context}...").send()
        
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i: {e}").send()

@cl.action_callback("select_multiple")
async def on_select_multiple(action: cl.Action):
    """Handle multiple users selection."""
    try:
        users = action.payload.get("users", [])
        context = action.payload.get("context", "task")
        
        if not users:
            await cl.Message(content="âŒ KhÃ´ng cÃ³ user nÃ o Ä‘á»ƒ chá»n").send()
            return
        
        # Create checkboxes for user selection
        content = "â˜‘ï¸ **Chá»n nhiá»u ngÆ°á»i:**\n\n"
        for idx, user in enumerate(users[:10], 1):
            name = user.get('name', 'Unknown')
            email = user.get('email', '')
            content += f"{idx}. {name} ({email})\n"
        
        content += "\nðŸ’¡ GÃµ sá»‘ thá»© tá»± cÃ¡ch nhau bá»Ÿi dáº¥u pháº©y (vd: `1,3,5`) Ä‘á»ƒ chá»n"
        
        # Store users list for next message
        cl.user_session.set("pending_multiple_selection", {
            "users": users,
            "context": context
        })
        
        await cl.Message(content=content).send()
        
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i: {e}").send()

@cl.action_callback("cancel_selection")
async def on_cancel_selection(action: cl.Action):
    """Handle cancel selection."""
    cl.user_session.set("selected_assigned_to", None)
    cl.user_session.set("pending_multiple_selection", None)
    await cl.Message(content="âŒ ÄÃ£ há»§y chá»n ngÆ°á»i dÃ¹ng").send()

@cl.action_callback("ack_task")
async def on_acknowledge_task(action: cl.Action):
    """Handle task acknowledgment."""
    try:
        # Prefer task_id from payload, fallback to parsing name for legacy actions
        task_id_value = action.payload.get("task_id") if action.payload else None

        if task_id_value is None:
            parts = (action.name or "").split("_")
            last_part = parts[-1] if parts else ""
            if last_part.isdigit():
                task_id_value = int(last_part)

        if task_id_value is None:
            await cl.Message(content="âŒ Lá»—i: KhÃ´ng láº¥y Ä‘Æ°á»£c task_id").send()
            return

        task_id = int(task_id_value)
        user_email = cl.user_session.get("user_email")
        
        if not user_email:
            await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_email").send()
            return
        
        import task_manager as tm
        global TASK_ACK_STATUS
        user_key = user_email.lower()
        
        # Acknowledge task
        success = await asyncio.to_thread(tm.acknowledge_task, task_id, user_email)
        
        if success:
            # ÄÃ¡nh dáº¥u ACK Ä‘á»ƒ poller dá»«ng nháº¯c
            ack_key = f"{user_key}:{task_id}"
            TASK_ACK_STATUS[ack_key] = True
            await asyncio.to_thread(_mark_notifications_sent_by_task_sync, user_key, task_id)
            
            # Get task info
            task = await asyncio.to_thread(tm.get_task_by_id, task_id)
            
            if task:
                await cl.Message(
                    content=f"âœ… **ÄÃ£ xÃ¡c nháº­n nháº­n task #{task_id}**\n\n"
                           f"ðŸ“‹ {task.get('title', 'Untitled')}\n"
                           f"â° Háº¡n: {task.get('due_date', 'N/A')}\n\n"
                           f"ðŸ’¡ _Task Ä‘Ã£ Ä‘Æ°á»£c Ä‘Ã¡nh dáº¥u lÃ  Ä‘Ã£ xÃ¡c nháº­n trong há»‡ thá»‘ng_"
                ).send()
            else:
                await cl.Message(content=f"âœ… ÄÃ£ xÃ¡c nháº­n nháº­n task #{task_id}").send()
        else:
            await cl.Message(content=f"âŒ Lá»—i khi xÃ¡c nháº­n task #{task_id}").send()
            
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i: {e}").send()
        print(f"[Action] Error in acknowledge_task: {e}")

# =========================================================
# ACTION CALLBACKS: TASK MANAGEMENT
# =========================================================

@cl.action_callback("view_tasks")
async def on_view_tasks(action: cl.Action):
    """Hiá»ƒn thá»‹ TaskGrid Ä‘á»ƒ xem vÃ  edit tasks."""
    try:
        import task_manager as tm
        user_email = cl.user_session.get("user_email")
        tasks = await asyncio.to_thread(tm.get_tasks, user_email=user_email, status="pending")
        
        # Táº¡o CustomElement vá»›i TaskGrid
        grid_html = f"""
        <link rel="stylesheet" href="/public/elements/TaskGrid.css">
        <script src="/public/elements/TaskGrid.jsx" type="text/babel"></script>
        <div id="task-grid-root" data-tasks='{json.dumps(tasks, ensure_ascii=False)}'></div>
        """
        
        element = CustomElement(
            name="TaskGrid",
            content=grid_html,
            display="inline"
        )
        
        await cl.Message(
            content=f"âœ… ÄÃ£ hiá»ƒn thá»‹ {len(tasks)} cÃ´ng viá»‡c trong grid tÆ°Æ¡ng tÃ¡c",
            elements=[element]
        ).send()
        
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i khi load tasks: {e}").send()
        print(f"[Action] Error in view_tasks: {e}")

# Handler cho edit task riÃªng láº» (pattern: edit_task)
@cl.action_callback("edit_task")
async def on_edit_single_task(action: cl.Action):
    """Hiá»ƒn thá»‹ popup edit cho 1 task cá»¥ thá»ƒ."""
    try:
        # Extract task_id from payload or legacy action name
        task_id_value = action.payload.get("task_id") if action.payload else None

        if task_id_value is None:
            parts = (action.name or "").split("_")
            last_part = parts[-1] if parts else ""
            if last_part.isdigit():
                task_id_value = int(last_part)

        if task_id_value is None:
            await cl.Message(content="âŒ KhÃ´ng xÃ¡c Ä‘á»‹nh Ä‘Æ°á»£c task cáº§n chá»‰nh sá»­a").send()
            return

        task_id = int(task_id_value)
        
        import task_manager as tm
        task = await asyncio.to_thread(tm.get_task_by_id, task_id)
        
        if not task:
            await cl.Message(content=f"âŒ KhÃ´ng tÃ¬m tháº¥y task #{task_id}").send()
            return
        
        # Táº¡o CustomElement vá»›i TaskGrid (chá»‰ hiá»ƒn thá»‹ 1 task)
        grid_html = f"""
        <link rel="stylesheet" href="/public/elements/TaskGrid.css">
        <script src="/public/elements/TaskGrid.jsx" type="text/babel"></script>
        <div id="task-grid-root" data-tasks='[{json.dumps(task, ensure_ascii=False)}]'></div>
        """
        
        element = CustomElement(
            name="TaskEditPopup",
            content=grid_html,
            display="inline"
        )
        
        await cl.Message(
            content=f"âœï¸ **Chá»‰nh sá»­a: {task.get('title', 'Task')}**",
            elements=[element]
        ).send()
        
    except Exception as e:
        await cl.Message(content=f"âŒ Lá»—i: {e}").send()
        print(f"[Action] Error in edit_single_task: {e}")

@cl.action_callback("new_chat")
async def on_new_chat(action: cl.Action):
    """YÃªu cáº§u ngÆ°á»i dÃ¹ng táº£i láº¡i trang."""
    await cl.Message(content="âœ¨ **Vui lÃ²ng lÃ m má»›i (F5) trÃ¬nh duyá»‡t cá»§a báº¡n Ä‘á»ƒ báº¯t Ä‘áº§u má»™t cuá»™c trÃ² chuyá»‡n má»›i.**").send()
    # DÃ²ng "await cl.Reload().send()" Ä‘Ã£ bá»‹ xÃ³a vÃ¬ khÃ´ng cÃ²n Ä‘Æ°á»£c há»— trá»£

# (THAY THáº¾ HÃ€M NÃ€Y - khoáº£ng dÃ²ng 2480)
@cl.action_callback("show_session_list")
async def on_show_session_list(action: cl.Action):
    """
    Sá»¬A Lá»–I (11): DÃ¹ng cl.run_sync cho list_sessions
    Sá»¬A Lá»–I (User): Láº¥y tÃªn há»™i thoáº¡i
    """
    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_id_str.").send()
        return

    # Sá»¬A: `sessions` bÃ¢y giá» lÃ  List[dict]
    sessions = await asyncio.to_thread(list_sessions, user_id_str)
    
    if not sessions:
        await cl.Message(content="KhÃ´ng tÃ¬m tháº¥y há»™i thoáº¡i cÅ© nÃ o.").send()
        return

    # Sá»¬A: DÃ¹ng dict Ä‘á»ƒ táº¡o label vÃ  payload
    actions = [
        cl.Action(
            name="load_specific_session",
            label=f"ðŸ’¬ {s['label']}", # <-- DÃ¹ng 'label' tá»« dict
            payload={"session_id": s['session_id']} # <-- DÃ¹ng 'session_id'
        ) 
        for s in sessions
    ]
    
    # (GIá»® NGUYÃŠN HÃ€NH VI CÅ¨: Gá»­i tin nháº¯n má»›i)
    # LÃ½ do: Äá»ƒ khÃ´ng ghi Ä‘Ã¨ máº¥t nÃºt "Cuá»™c trÃ² chuyá»‡n má»›i"
    await cl.Message(
        content="Vui lÃ²ng chá»n há»™i thoáº¡i Ä‘á»ƒ táº£i:", 
        actions=actions
    ).send()

async def replay_history(chat_history: list):
    """
    (Sá»¬A Láº I) PhÃ¡t láº¡i lá»‹ch sá»­ ra UI VÃ€ tráº£ vá» danh sÃ¡ch
    cÃ¡c elements (tin nháº¯n) Ä‘Ã£ táº¡o.
    """
    new_elements = [] # <-- Má»šI
    if not chat_history:
        msg = await cl.Message(content="(Há»™i thoáº¡i nÃ y chÆ°a cÃ³ ná»™i dung)").send()
        new_elements.append(msg)
        return new_elements
    for m in chat_history:
        role = (m.get("role") or m.get("sender") or m.get("author") or "").lower()
        content = m.get("content") or m.get("text") or ""
        if not content:
            continue
        if role in ("user", "human"):
            msg = await cl.Message(author="Báº¡n", content=content).send()
            new_elements.append(msg)
        else:
            msg = await cl.Message(author="Trá»£ lÃ½", content=content).send()
            new_elements.append(msg)
    return new_elements

# (TÃ¬m hÃ m on_load_specific_session vÃ  THAY THáº¾ báº±ng hÃ m nÃ y)
@cl.action_callback("load_specific_session")
async def on_load_specific_session(action: cl.Action):
    """Sá»¬A Lá»–I TREO (12): DÃ¹ng cl.run_sync cho load_chat_history"""
    
    user_id_str = cl.user_session.get("user_id_str")
    if not user_id_str:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng tÃ¬m tháº¥y user_id_str.").send()
        return
        
    session_id = action.payload.get("session_id")
    if not session_id:
        await cl.Message(content="âŒ Lá»—i: KhÃ´ng nháº­n Ä‘Æ°á»£c session_id.").send()
        return

    # --- Sá»¬A Lá»–I TREO (12) ---
    history = await asyncio.to_thread(load_chat_history, user_id_str, session_id) 
    
    if not history:
        await cl.Message(content=f"âŒ Lá»—i: KhÃ´ng táº£i Ä‘Æ°á»£c {session_id} hoáº·c file bá»‹ rá»—ng.").send()
        return

    try:
        all_elements = cl.user_session.get("elements", [])
        for el in all_elements:
            await el.remove()
        cl.user_session.set("elements", [])
    except Exception as e:
        print(f"Lá»—i dá»n dáº¹p UI: {e}")
    
    loading_msg = await cl.Message(content=f"âœ… Äang tải hội thoại: **{session_id}**...").send()

    cl.user_session.set("session_id", session_id)
    cl.user_session.set("chat_history", history)
    
    replayed_elements = await replay_history(history)
    
    new_elements_list = [loading_msg] + replayed_elements
    cl.user_session.set("elements", new_elements_list)


