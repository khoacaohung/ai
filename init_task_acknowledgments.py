"""
Initialize task_acknowledgments table for tracking task acceptance
"""
from postgres_utils import execute_query

def init_task_acknowledgments_table():
    """Create task_acknowledgments table in PostgreSQL"""
    
    # Create table
    execute_query("""
        CREATE TABLE IF NOT EXISTS task_acknowledgments (
            id SERIAL PRIMARY KEY,
            task_id INTEGER NOT NULL,
            user_email TEXT NOT NULL,
            acknowledged BOOLEAN DEFAULT FALSE,
            acknowledged_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(task_id, user_email)
        );
    """)
    
    # Create indexes
    execute_query("CREATE INDEX IF NOT EXISTS idx_task_ack_task_id ON task_acknowledgments(task_id);")
    execute_query("CREATE INDEX IF NOT EXISTS idx_task_ack_user ON task_acknowledgments(user_email);")
    execute_query("CREATE INDEX IF NOT EXISTS idx_task_ack_status ON task_acknowledgments(acknowledged);")
    
    print("✅ [Task Acknowledgments] Table initialized")

if __name__ == "__main__":
    from postgres_utils import init_connection_pool, close_connection_pool
    
    try:
        init_connection_pool()
        init_task_acknowledgments_table()
        print("✅ Task acknowledgments table created successfully!")
    finally:
        close_connection_pool()
