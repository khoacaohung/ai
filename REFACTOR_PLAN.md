# 🏗️ REFACTOR PLAN - Tách Core Logic Ra Khỏi Chainlit

## 🎯 Mục Tiêu

Tạo một kiến trúc mà **CẢ CHAINLIT VÀ API ĐỀU GỌI CHUNG 1 CORE LOGIC**:

- ✅ Khi sửa logic → cả Chainlit UI và API đều cập nhật
- ✅ Không duplicate code
- ✅ Dễ maintain và test

## 📐 Kiến Trúc Mới

```
┌─────────────────────────────────────────────────────────────────┐
│                    CORE_LOGIC.PY (NEW)                          │
│                  (Business Logic Layer)                         │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ class UserContext:                                       │  │
│  │   - user_email, user_name, is_admin                     │  │
│  │   - llm, vectorstore, embeddings                        │  │
│  │   - task_manager, file_manager, etc.                    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ class ToolExecutor:                                      │  │
│  │   def __init__(self, context: UserContext)              │  │
│  │                                                          │  │
│  │   async def execute_hoi_thong_tin(cau_hoi):             │  │
│  │     # FULL logic từ app.py                              │  │
│  │     # Return: {"type": "text"|"actions"|"grid", ...}    │  │
│  │                                                          │  │
│  │   async def execute_luu_thong_tin(...)                  │  │
│  │   async def execute_tao_cong_viec(...)                  │  │
│  │   # ... 30+ tools                                       │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ class CoreLogicEngine:                                   │  │
│  │   def __init__(self, context: UserContext)              │  │
│  │                                                          │  │
│  │   async def process_message(message: str)                │  │
│  │     # Build agent with tools                            │  │
│  │     # Execute với hybrid 2-step logic                   │  │
│  │     # Return structured data                            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                    ▲                              ▲
                    │                              │
                    │ import                       │ import
                    │                              │
        ┌───────────┴──────────┐      ┌───────────┴──────────┐
        │     APP.PY           │      │   API_SERVER.PY      │
        │  (UI Adapter)        │      │   (API Adapter)      │
        │                      │      │                      │
        │ @cl.on_message       │      │ @app.route           │
        │ async def on_msg():  │      │ def api_chat():      │
        │   # 1. Create ctx   │      │   # 1. Create ctx    │
        │   context = UserCtx( │      │   context = UserCtx( │
        │     user_email=...,  │      │     user_email=...,  │
        │     llm=session.llm, │      │     llm=new_llm(),   │
        │     vectorstore=...  │      │     vectorstore=...  │
        │   )                  │      │   )                  │
        │                      │      │                      │
        │   # 2. Execute       │      │   # 2. Execute       │
        │   engine = CoreLogic │      │   engine = CoreLogic │
        │   result = await     │      │   result = await     │
        │     engine.process() │      │     engine.process() │
        │                      │      │                      │
        │   # 3. Render UI     │      │   # 3. Return JSON   │
        │   if result["type"]  │      │   return jsonify(    │
        │     == "actions":    │      │     result           │
        │     actions = [      │      │   )                  │
        │       cl.Action(...) │      │                      │
        │     ]                │      │                      │
        │     await cl.Message │      │                      │
        │       (actions=...)  │      │                      │
        └──────────────────────┘      └──────────────────────┘
```

## 🔑 Key Points

### 1. UserContext Class
```python
@dataclass
class UserContext:
    """Context chứa tất cả dependencies cho một user session"""
    # User info
    user_email: str
    user_name: str = ""
    is_admin: bool = False
    mode: str = "AGENT"
    
    # LLMs & RAG
    llm_logic: ChatOpenAI = None
    llm_vision: ChatOpenAI = None
    vectorstore: PGVector = None
    embeddings: OpenAIEmbeddings = None
    retriever: Any = None
    
    # Business modules (optional - có thể init trong __post_init__)
    task_manager: Any = None
    file_manager: Any = None
    note_manager: Any = None
    
    # Chat history
    chat_history: List[dict] = field(default_factory=list)
    
    # Session data (từ cl.user_session hoặc API)
    session_data: Dict[str, Any] = field(default_factory=dict)
```

### 2. ToolExecutor Class
```python
class ToolExecutor:
    """Executor cho từng tool - chứa FULL logic từ app.py"""
    
    def __init__(self, context: UserContext):
        self.ctx = context
    
    async def execute_hoi_thong_tin(self, cau_hoi: str) -> dict:
        """
        FULL logic từ app.py - không phụ thuộc cl.user_session
        
        Returns:
            {
                "type": "text" | "actions" | "grid" | "carousel",
                "content": "...",  # Text response
                "actions": [...],  # List of actions (nếu có)
                "elements": [...], # UI elements data
                "metadata": {...}  # Extra data
            }
        """
        # Copy toàn bộ logic từ app.py hoi_thong_tin
        # Thay:
        #   cl.user_session.get("llm_logic") → self.ctx.llm_logic
        #   cl.Message(...).send() → return {"type": "actions", ...}
        pass
```

### 3. App.py Adapter
```python
# app.py
@cl.on_chat_start
async def setup_chat_session(user: cl.User):
    # Initialize LLMs, vectorstore như cũ
    llm_logic = ChatOpenAI(...)
    vectorstore = ...
    
    # Lưu vào session
    cl.user_session.set("llm_logic", llm_logic)
    cl.user_session.set("vectorstore", vectorstore)
    # ...

@cl.on_message
async def on_message(message: cl.Message):
    # 1. Create context từ cl.user_session
    from core_logic import UserContext, CoreLogicEngine
    
    context = UserContext(
        user_email=cl.user_session.get("user_email"),
        user_name=cl.user_session.get("user_name"),
        is_admin=cl.user_session.get("is_admin", False),
        mode=cl.user_session.get("mode", "AGENT"),
        llm_logic=cl.user_session.get("llm_logic"),
        llm_vision=cl.user_session.get("llm_vision"),
        vectorstore=cl.user_session.get("vectorstore"),
        embeddings=cl.user_session.get("embeddings"),
        retriever=cl.user_session.get("retriever"),
        chat_history=cl.user_session.get("chat_history", []),
        session_data=cl.user_session.get_dict()  # Pass all session data
    )
    
    # 2. Execute
    engine = CoreLogicEngine(context)
    result = await engine.process_message(message.content)
    
    # 3. Render UI based on result type
    if result["type"] == "text":
        await cl.Message(content=result["content"]).send()
    
    elif result["type"] == "actions":
        actions = [
            cl.Action(
                name=a["name"],
                label=a["label"],
                payload=a["payload"]
            ) for a in result["actions"]
        ]
        await cl.Message(
            content=result["content"],
            actions=actions
        ).send()
    
    elif result["type"] == "grid":
        await cl.Message(
            content=result["content"],
            elements=[
                cl.CustomElement(
                    name=result["grid_type"],
                    props=result["grid_props"]
                )
            ]
        ).send()
    
    # ... handle other types
```

### 4. API Server Adapter
```python
# api_server.py
@app.route("/api/chat", methods=["POST"])
async def api_chat():
    from core_logic import UserContext, CoreLogicEngine
    
    data = request.json
    
    # 1. Create context từ API request
    context = UserContext(
        user_email=data["user_email"],
        user_name=data.get("user_name", ""),
        is_admin=data.get("is_admin", False),
        mode=data.get("mode", "AGENT"),
        llm_logic=ChatOpenAI(...),  # Init mới cho mỗi request
        vectorstore=get_shared_vectorstore(),  # Shared instance
        # ...
    )
    
    # 2. Execute (CÙNG CODE với app.py)
    engine = CoreLogicEngine(context)
    result = await engine.process_message(data["message"])
    
    # 3. Return JSON trực tiếp
    return jsonify(result)
```

## 📝 Implementation Steps

### Phase 1: Extract Tool Logic
- [ ] Tạo `UserContext` dataclass
- [ ] Tạo `ToolExecutor` class
- [ ] Copy logic của `hoi_thong_tin` tool (test case)
- [ ] Test với cả app.py và API

### Phase 2: Migrate All Tools
- [ ] Copy tất cả 30+ tools vào `ToolExecutor`
- [ ] Refactor từng tool:
  - Thay `cl.user_session.get()` → `self.ctx.<field>`
  - Thay `cl.Message()` → return data structure
  - Thay `cl.Action()` → return action data
  - Thay `cl.CustomElement()` → return element data

### Phase 3: Build Agent
- [ ] Tạo `CoreLogicEngine` class
- [ ] Copy hybrid 2-step agent logic
- [ ] Wrap ToolExecutor methods thành LangChain @tool

### Phase 4: Update Adapters
- [ ] Update `app.py` để dùng `CoreLogicEngine`
- [ ] Update `api_server.py` để dùng `CoreLogicEngine`
- [ ] Test cả 2 flows

### Phase 5: Clean Up
- [ ] Remove duplicate code từ app.py
- [ ] Update documentation
- [ ] Add tests

## ✅ Benefits

1. **Single Source of Truth**: Logic chỉ có ở 1 nơi (core_logic.py)
2. **Easy Maintenance**: Sửa 1 lần, update cả Chainlit và API
3. **Testable**: Có thể test business logic mà không cần Chainlit
4. **Flexible**: Dễ thêm adapter mới (CLI, Telegram bot, etc.)
5. **Type Safe**: Dùng dataclass + type hints

## 🚨 Challenges

1. **Large Refactor**: 30+ tools, ~3000 lines code
2. **UI Dependencies**: Nhiều tool dùng cl.Message, cl.Action
3. **Session State**: Phải migrate session data vào context
4. **Testing**: Cần test kỹ để không break existing features

## 🎬 Next Steps

1. **Review plan này** - Xác nhận approach
2. **Start Phase 1** - Implement UserContext + ToolExecutor (1 tool test)
3. **Iterate** - Từng tool một cho đến khi done
