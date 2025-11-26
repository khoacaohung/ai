"""
Migration script to add 'status' column to tasks table in PostgreSQL.
This script should be run ONCE before deploying the new task status feature.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

from postgres_utils import execute_query, test_connection, init_connection_pool

def check_column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    query = """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = %s AND column_name = %s
    """
    result = execute_query(query, (table_name, column_name), fetch=True)
    return len(result) > 0 if result else False

def check_table_exists(table_name: str) -> bool:
    """Check if a table exists."""
    query = """
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_name = %s
    """
    result = execute_query(query, (table_name,), fetch=True)
    return len(result) > 0 if result else False

def create_tasks_table():
    """Create tasks table if it doesn't exist."""
    print("📋 Creating tasks table...")
    
    query = """
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            user_email TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            priority TEXT DEFAULT 'medium',
            tags JSONB,
            assigned_to TEXT,
            assigned_by TEXT,
            recurrence_rule TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        );
    """
    
    try:
        execute_query(query)
        print("✅ Tasks table created/verified successfully")
        return True
    except Exception as e:
        print(f"❌ Error creating tasks table: {e}")
        return False

def create_task_acknowledgments_table():
    """Create task_acknowledgments table if it doesn't exist."""
    print("📋 Creating task_acknowledgments table...")
    
    query = """
        CREATE TABLE IF NOT EXISTS task_acknowledgments (
            id SERIAL PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            user_email VARCHAR(255) NOT NULL,
            acknowledged BOOLEAN DEFAULT FALSE,
            acknowledged_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(task_id, user_email)
        );
    """
    
    try:
        execute_query(query)
        print("✅ Task_acknowledgments table created/verified successfully")
        return True
    except Exception as e:
        print(f"❌ Error creating task_acknowledgments table: {e}")
        return False

def add_status_column():
    """Add status column to tasks table if it doesn't exist."""
    print("📋 Checking for 'status' column in tasks table...")
    
    if check_column_exists('tasks', 'status'):
        print("✅ Column 'status' already exists in tasks table")
        return True
    
    print("⏳ Adding 'status' column to tasks table...")
    
    query = """
        ALTER TABLE tasks 
        ADD COLUMN status VARCHAR(50) DEFAULT 'pending';
    """
    
    try:
        execute_query(query)
        print("✅ Added 'status' column successfully")
        return True
    except Exception as e:
        print(f"❌ Error adding status column: {e}")
        return False

def update_existing_tasks_status():
    """Update status for existing tasks based on their state."""
    print("⏳ Updating status for existing tasks...")
    
    # Tasks that are completed (have completed_at timestamp)
    query1 = """
        UPDATE tasks 
        SET status = 'completed' 
        WHERE completed_at IS NOT NULL AND (status IS NULL OR status = 'pending');
    """
    
    # Tasks that have assigned_to but not acknowledged
    query2 = """
        UPDATE tasks 
        SET status = 'pending_acceptance' 
        WHERE assigned_to IS NOT NULL 
          AND completed_at IS NULL 
          AND (status IS NULL OR status = 'pending')
          AND NOT EXISTS (
              SELECT 1 FROM task_acknowledgments ta 
              WHERE ta.task_id = tasks.id AND ta.acknowledged = TRUE
          );
    """
    
    # Tasks that have been acknowledged
    query3 = """
        UPDATE tasks 
        SET status = 'in_progress' 
        WHERE assigned_to IS NOT NULL 
          AND completed_at IS NULL 
          AND EXISTS (
              SELECT 1 FROM task_acknowledgments ta 
              WHERE ta.task_id = tasks.id AND ta.acknowledged = TRUE
          );
    """
    
    try:
        execute_query(query1)
        print("  ✅ Updated completed tasks")
        
        execute_query(query2)
        print("  ✅ Updated pending_acceptance tasks")
        
        execute_query(query3)
        print("  ✅ Updated in_progress tasks")
        
        return True
    except Exception as e:
        print(f"❌ Error updating existing tasks: {e}")
        return False

def create_indexes():
    """Create useful indexes for better query performance."""
    print("📋 Creating indexes...")
    
    indexes = [
        ("idx_tasks_user_email", "CREATE INDEX IF NOT EXISTS idx_tasks_user_email ON tasks(user_email);"),
        ("idx_tasks_status", "CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);"),
        ("idx_tasks_assigned_to", "CREATE INDEX IF NOT EXISTS idx_tasks_assigned_to ON tasks(assigned_to);"),
        ("idx_task_ack_task_id", "CREATE INDEX IF NOT EXISTS idx_task_ack_task_id ON task_acknowledgments(task_id);"),
        ("idx_task_ack_user_email", "CREATE INDEX IF NOT EXISTS idx_task_ack_user_email ON task_acknowledgments(user_email);"),
    ]
    
    for idx_name, query in indexes:
        try:
            execute_query(query)
            print(f"  ✅ Index {idx_name} created/verified")
        except Exception as e:
            print(f"  ⚠️ Index {idx_name}: {e}")
    
    return True

def verify_migration():
    """Verify the migration was successful."""
    print("\n" + "="*60)
    print("VERIFICATION")
    print("="*60)
    
    # Check tasks table
    if check_table_exists('tasks'):
        print("✅ tasks table exists")
        
        # Check columns
        columns_to_check = ['id', 'user_email', 'title', 'status', 'assigned_to', 'completed_at']
        for col in columns_to_check:
            if check_column_exists('tasks', col):
                print(f"  ✅ Column '{col}' exists")
            else:
                print(f"  ❌ Column '{col}' MISSING")
    else:
        print("❌ tasks table does not exist")
    
    # Check task_acknowledgments table
    if check_table_exists('task_acknowledgments'):
        print("✅ task_acknowledgments table exists")
    else:
        print("❌ task_acknowledgments table does not exist")
    
    # Show task status distribution
    try:
        result = execute_query("""
            SELECT status, COUNT(*) as count 
            FROM tasks 
            GROUP BY status 
            ORDER BY status;
        """, fetch=True)
        
        if result:
            print("\n📊 Task Status Distribution:")
            for row in result:
                print(f"  - {row['status'] or 'NULL'}: {row['count']} tasks")
    except Exception as e:
        print(f"⚠️ Could not get task statistics: {e}")

def main():
    """Main migration function."""
    print("\n" + "="*60)
    print("TASK STATUS MIGRATION SCRIPT")
    print("="*60)
    print("\nThis script will:")
    print("  1. Create tasks table if not exists")
    print("  2. Create task_acknowledgments table if not exists")
    print("  3. Add 'status' column to tasks table")
    print("  4. Update existing tasks with appropriate status")
    print("  5. Create useful indexes")
    print("="*60)
    
    # Test connection
    print("\n🔌 Testing PostgreSQL connection...")
    try:
        init_connection_pool()
        if not test_connection():
            print("❌ Cannot connect to PostgreSQL. Check your .env configuration.")
            return False
        print("✅ Connected to PostgreSQL")
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False
    
    # Run migrations
    success = True
    
    success = create_tasks_table() and success
    success = create_task_acknowledgments_table() and success
    success = add_status_column() and success
    success = update_existing_tasks_status() and success
    success = create_indexes() and success
    
    # Verify
    verify_migration()
    
    print("\n" + "="*60)
    if success:
        print("✅ MIGRATION COMPLETED SUCCESSFULLY")
    else:
        print("⚠️ MIGRATION COMPLETED WITH SOME ERRORS")
    print("="*60)
    
    return success

if __name__ == "__main__":
    result = main()
    sys.exit(0 if result else 1)
