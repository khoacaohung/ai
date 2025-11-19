// TaskManagerGrid.jsx - User Selection + Filters (top) + TaskGrid (bottom)
export default function TaskManagerGrid() {
  const data = props || {};
  const currentUserEmail = data.userEmail || "";
  const allUsers = Array.isArray(data.users) ? data.users : [];
  const initialTasks = Array.isArray(data.tasks) ? data.tasks : [];
  
  // State
  const [tasks, setTasks] = React.useState(initialTasks);
  const [selectedUsers, setSelectedUsers] = React.useState([]);
  const [searchQuery, setSearchQuery] = React.useState('');
  const [userSearchQuery, setUserSearchQuery] = React.useState('');
  const [fromDate, setFromDate] = React.useState('');
  const [toDate, setToDate] = React.useState('');
  const [createdByFilter, setCreatedByFilter] = React.useState('');
  const [assignedToFilter, setAssignedToFilter] = React.useState('');
  const [isLoading, setIsLoading] = React.useState(false);

  // Filter tasks based on all criteria
  const filteredTasks = tasks.filter(task => {
    // Task search query
    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      const title = (task.title || '').toLowerCase();
      const desc = (task.description || '').toLowerCase();
      if (!title.includes(query) && !desc.includes(query)) return false;
    }
    
    // Date range
    if (fromDate && task.due_date) {
      if (task.due_date < fromDate) return false;
    }
    if (toDate && task.due_date) {
      if (task.due_date > toDate) return false;
    }
    
    // Created by
    if (createdByFilter && task.assigned_by !== createdByFilter) return false;
    
    // Assigned to (from user selection)
    if (assignedToFilter && task.assigned_to !== assignedToFilter) return false;
    
    return true;
  });

  // Filter users by search
  const filteredUsers = allUsers.filter(user => {
    if (!userSearchQuery) return true;
    const query = userSearchQuery.toLowerCase();
    const name = (user.name || '').toLowerCase();
    const email = (user.email || '').toLowerCase();
    return name.includes(query) || email.includes(query);
  });

  // Handle user selection (toggle)
  const handleUserToggle = (user) => {
    const isSelected = selectedUsers.some(u => u.email === user.email);
    let newSelected;
    
    if (isSelected) {
      newSelected = selectedUsers.filter(u => u.email !== user.email);
    } else {
      newSelected = [...selectedUsers, user];
    }
    
    setSelectedUsers(newSelected);
  };

  // Apply user filter
  const handleApplyUserFilter = async () => {
    if (selectedUsers.length === 0) {
      alert('Vui lòng chọn ít nhất 1 user!');
      return;
    }
    
    // Set filter to first selected user (or can be comma-separated for multiple)
    setAssignedToFilter(selectedUsers[0].email);
    setIsLoading(true);
    
    try {
      const response = await fetch('http://localhost:8001/api/filter-user-tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selected_email: selectedUsers[0].email,
          current_user_email: currentUserEmail
        })
      });
      
      if (response.ok) {
        const result = await response.json();
        if (result.success) {
          setTasks(result.tasks || []);
        }
      }
    } catch (err) {
      console.error('[TaskManagerGrid] Error:', err);
    } finally {
      setIsLoading(false);
    }
  };

  // Reset all filters
  const handleResetFilters = () => {
    setSearchQuery('');
    setFromDate('');
    setToDate('');
    setCreatedByFilter('');
    setAssignedToFilter('');
    setSelectedUsers([]);
    setTasks(initialTasks);
  };

  return React.createElement('div', { style: { width: '100%', padding: '20px', background: '#f9fafb', minHeight: '100vh' } }, [
    // Styles
    React.createElement('style', { key: 'styles' }, `
      .tmg-container { max-width: 1400px; margin: 0 auto; }
      .tmg-section { background: white; border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
      .tmg-user-item {
        display: flex;
        align-items: center;
        padding: 10px;
        border-radius: 6px;
        margin-bottom: 6px;
        cursor: pointer;
        transition: all 0.2s;
        border: 1px solid #e5e7eb;
      }
      .tmg-user-item:hover { background: #f3f4f6; }
      .tmg-user-item.selected { background: #dbeafe; border-color: #3b82f6; }
      .tmg-checkbox {
        width: 18px;
        height: 18px;
        margin-right: 10px;
        cursor: pointer;
      }
      .tmg-filter-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 15px; }
      .tmg-filter-group { display: flex; flex-direction: column; }
      .tmg-filter-label { display: block; font-size: 13px; font-weight: 600; color: #374151; margin-bottom: 6px; }
      .tmg-input {
        width: 100%;
        padding: 8px 12px;
        border: 1px solid #d1d5db;
        border-radius: 6px;
        font-size: 14px;
        box-sizing: border-box;
      }
      .tmg-btn {
        padding: 10px 20px;
        border: none;
        border-radius: 6px;
        cursor: pointer;
        font-size: 14px;
        font-weight: 600;
        transition: all 0.2s;
      }
      .tmg-btn-primary { background: #3b82f6; color: white; }
      .tmg-btn-primary:hover { background: #2563eb; }
      .tmg-btn-secondary { background: #6b7280; color: white; }
      .tmg-btn-secondary:hover { background: #4b5563; }
    `),
    
    // Main Container
    React.createElement('div', { className: 'tmg-container', key: 'container' }, [
      React.createElement('h1', { 
        style: { margin: '0 0 20px 0', color: '#1f2937', fontSize: '28px' },
        key: 'title'
      }, '📊 Quản lý công việc'),
      
      // Top Section: User Selection + Filters
      React.createElement('div', { className: 'tmg-section', key: 'filters' }, [
        React.createElement('h2', { 
          style: { margin: '0 0 15px 0', fontSize: '18px', color: '#1f2937' },
          key: 'title'
        }, '🔍 Chọn người dùng và bộ lọc'),
        
        // User Search
        React.createElement('div', { style: { marginBottom: '15px' }, key: 'user-search' },
          React.createElement('input', {
            type: 'text',
            className: 'tmg-input',
            placeholder: '🔍 Tìm user theo tên hoặc email...',
            value: userSearchQuery,
            onChange: (e) => setUserSearchQuery(e.target.value)
          })
        ),
        
        // User List (max height with scroll)
        React.createElement('div', { 
          style: { maxHeight: '200px', overflow: 'auto', marginBottom: '20px', border: '1px solid #e5e7eb', borderRadius: '8px', padding: '10px' },
          key: 'users'
        },
          filteredUsers.length === 0
            ? React.createElement('p', { style: { color: '#9ca3af', textAlign: 'center' } }, 'Không tìm thấy user')
            : filteredUsers.map((user, idx) =>
                React.createElement('div', {
                  key: idx,
                  className: `tmg-user-item ${selectedUsers.some(u => u.email === user.email) ? 'selected' : ''}`,
                  onClick: () => handleUserToggle(user)
                }, [
                  React.createElement('input', {
                    type: 'checkbox',
                    className: 'tmg-checkbox',
                    checked: selectedUsers.some(u => u.email === user.email),
                    onChange: () => {},
                    key: 'checkbox'
                  }),
                  React.createElement('div', { key: 'info' }, [
                    React.createElement('div', { 
                      style: { fontWeight: 600, fontSize: '14px' },
                      key: 'name'
                    }, user.name || user.email.split('@')[0]),
                    React.createElement('div', { 
                      style: { fontSize: '12px', color: '#6b7280' },
                      key: 'email'
                    }, user.email)
                  ])
                ])
              )
        ),
        
        // Filter Row
        React.createElement('div', { className: 'tmg-filter-row', key: 'filter-row' }, [
          // Task Search
          React.createElement('div', { className: 'tmg-filter-group', key: 'task-search' }, [
            React.createElement('label', { className: 'tmg-filter-label', key: 'label' }, 'Tìm task'),
            React.createElement('input', {
              type: 'text',
              className: 'tmg-input',
              placeholder: 'Tên task...',
              value: searchQuery,
              onChange: (e) => setSearchQuery(e.target.value),
              key: 'input'
            })
          ]),
          
          // From Date
          React.createElement('div', { className: 'tmg-filter-group', key: 'from' }, [
            React.createElement('label', { className: 'tmg-filter-label', key: 'label' }, 'Từ ngày'),
            React.createElement('input', {
              type: 'date',
              className: 'tmg-input',
              value: fromDate,
              onChange: (e) => setFromDate(e.target.value),
              key: 'input'
            })
          ]),
          
          // To Date
          React.createElement('div', { className: 'tmg-filter-group', key: 'to' }, [
            React.createElement('label', { className: 'tmg-filter-label', key: 'label' }, 'Đến ngày'),
            React.createElement('input', {
              type: 'date',
              className: 'tmg-input',
              value: toDate,
              onChange: (e) => setToDate(e.target.value),
              key: 'input'
            })
          ]),
          
          // Created By
          React.createElement('div', { className: 'tmg-filter-group', key: 'creator' }, [
            React.createElement('label', { className: 'tmg-filter-label', key: 'label' }, 'Người tạo'),
            React.createElement('select', {
              className: 'tmg-input',
              value: createdByFilter,
              onChange: (e) => setCreatedByFilter(e.target.value),
              key: 'input'
            }, [
              React.createElement('option', { value: '', key: 'all' }, 'Tất cả'),
              ...allUsers.map((user, idx) =>
                React.createElement('option', { 
                  value: user.email, 
                  key: idx 
                }, user.name || user.email.split('@')[0])
              )
            ])
          ])
        ]),
        
        // Action Buttons
        React.createElement('div', { 
          style: { display: 'flex', gap: '10px', marginTop: '15px' },
          key: 'buttons'
        }, [
          React.createElement('button', {
            className: 'tmg-btn tmg-btn-primary',
            onClick: handleApplyUserFilter,
            disabled: selectedUsers.length === 0 || isLoading,
            key: 'apply'
          }, isLoading ? '⏳ Đang tải...' : `✓ Áp dụng (${selectedUsers.length} user)`),
          React.createElement('button', {
            className: 'tmg-btn tmg-btn-secondary',
            onClick: handleResetFilters,
            key: 'reset'
          }, '🔄 Reset tất cả')
        ])
      ]),
      
      // Bottom Section: TaskGrid Component
      React.createElement('div', { key: 'taskgrid' },
        React.createElement(TaskGrid, {
          props: {
            title: `📋 Danh sách công việc (${filteredTasks.length})`,
            tasks: filteredTasks,
            stats: {}
          }
        })
      )
    ])
  ]);
}

// Import TaskGrid component (must be available in same directory)
const TaskGrid = (() => {
  try {
    // Attempt to load TaskGrid from global scope or module
    if (typeof window !== 'undefined' && window.TaskGrid) {
      return window.TaskGrid;
    }
    // Fallback: load from elements
    const script = document.createElement('script');
    script.src = '/public/elements/TaskGrid.jsx';
    document.head.appendChild(script);
    return window.TaskGrid;
  } catch (e) {
    console.error('[TaskManagerGrid] Cannot load TaskGrid:', e);
    // Return simple fallback component
    return function FallbackTaskGrid() {
      return React.createElement('div', { 
        style: { padding: '20px', textAlign: 'center', color: '#ef4444' }
      }, '❌ Không thể load TaskGrid component');
    };
  }
})();
