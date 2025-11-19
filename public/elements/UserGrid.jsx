// UserGrid.jsx - Component chọn user(s) với checkbox
export default function UserGrid() {
  const data = props || {};
  const users = Array.isArray(data.users) ? data.users : [];
  const context = data.context || "task";
  const actionType = data.actionType || "select"; // "select" hoặc "filter"
  const userEmail = data.userEmail || ""; // Current user email
  const [selectedUsers, setSelectedUsers] = React.useState([]);
  const [searchQuery, setSearchQuery] = React.useState('');
  const [isLoading, setIsLoading] = React.useState(false);
  const [taskData, setTaskData] = React.useState(null); // Store task data for popup

  // Filter users based on search (match any part of name or email)
  const filteredUsers = users.filter(user => {
    if (!searchQuery.trim()) return true;
    
    const query = searchQuery.toLowerCase().trim();
    const name = (user.name || '').toLowerCase();
    const email = (user.email || '').toLowerCase();
    
    // Match full name or email
    if (name.includes(query) || email.includes(query)) return true;
    
    // Match individual name parts (first, middle, last)
    const nameParts = name.split(/\s+/);
    for (const part of nameParts) {
      if (part.startsWith(query) || part.includes(query)) return true;
    }
    
    // Match email username (before @)
    const emailParts = email.split('@')[0].split(/[._-]/);
    for (const part of emailParts) {
      if (part.startsWith(query) || part.includes(query)) return true;
    }
    
    return false;
  });

  const handleCheckbox = (email) => {
    if (selectedUsers.includes(email)) {
      setSelectedUsers(selectedUsers.filter(e => e !== email));
    } else {
      setSelectedUsers([...selectedUsers, email]);
    }
  };

  const handleSelectAll = () => {
    if (selectedUsers.length === filteredUsers.length) {
      setSelectedUsers([]);
    } else {
      setSelectedUsers(filteredUsers.map(u => u.email));
    }
  };

  const handleConfirm = async () => {
    if (selectedUsers.length === 0) {
      alert('Vui lòng chọn ít nhất 1 user');
      return;
    }

    const selectedEmail = selectedUsers[0];
    console.log('[UserGrid] Selected:', selectedEmail);
    
    // Get user name for command
    const selectedUser = users.find(u => u.email === selectedEmail);
    const userName = selectedUser ? (selectedUser.name || selectedEmail.split('@')[0]) : selectedEmail.split('@')[0];
    
    setIsLoading(true);
    
    try {
      if (actionType === 'filter') {
        // Fetch tasks and display in popup
        console.log('[UserGrid] Fetching tasks for:', selectedEmail);
        
        const response = await fetch('http://localhost:8001/api/filter-user-tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            selected_email: selectedEmail,
            current_user_email: userEmail
          })
        });
        
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        
        const result = await response.json();
        console.log('[UserGrid] API Response:', result);
        
        if (result.success) {
          // Display tasks in popup
          setTaskData({
            userName: result.target_name || userName,
            tasks: result.tasks || [],
            message: result.message
          });
        } else {
          alert('❌ ' + (result.message || 'Không thể tải công việc'));
        }
      } else {
        // Store selection for task creation
        const storeResponse = await fetch('http://localhost:8001/api/store-selection', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            selected_emails: selectedUsers,
            context: context,
            action_type: actionType,
            current_user_email: userEmail
          })
        });
        
        if (storeResponse.ok) {
          alert(`✅ Đã chọn ${selectedUsers.length} user`);
        } else {
          alert('⚠️ Lỗi khi lưu lựa chọn');
        }
      }
    } catch (err) {
      console.error('[UserGrid] Error:', err);
      alert('❌ Lỗi kết nối:\n' + err.message + '\n\nKiểm tra xem API server (port 8001) đã chạy chưa?');
    } finally {
      setIsLoading(false);
    }
  };

  return React.createElement('div', { style: { fontFamily: 'system-ui', padding: '20px', background: '#f9fafb', borderRadius: '8px' } }, [
    // Header
    React.createElement('div', { style: { marginBottom: '20px' }, key: 'header' }, [
      React.createElement('h3', { style: { margin: '0 0 10px 0', color: '#1f2937' }, key: 'title' }, 
        actionType === 'filter' ? '🔍 Chọn user để xem công việc' : '👥 Chọn người được giao'
      ),
      React.createElement('p', { style: { margin: 0, color: '#6b7280', fontSize: '14px' }, key: 'desc' },
        `Tìm thấy ${users.length} user. Đã chọn: ${selectedUsers.length}`
      )
    ]),

    // Search
    React.createElement('input', {
      type: 'text',
      placeholder: '🔍 Tìm theo tên hoặc email...',
      value: searchQuery,
      onChange: (e) => setSearchQuery(e.target.value),
      style: {
        width: '100%',
        padding: '10px 12px',
        border: '1px solid #d1d5db',
        borderRadius: '6px',
        fontSize: '14px',
        marginBottom: '15px',
        boxSizing: 'border-box'
      },
      key: 'search'
    }),

    // Table
    React.createElement('div', { style: { background: 'white', borderRadius: '8px', overflow: 'hidden', border: '1px solid #e5e7eb', marginBottom: '15px' }, key: 'table-container' },
      React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse' } }, [
        React.createElement('thead', { style: { background: '#f3f4f6' }, key: 'thead' },
          React.createElement('tr', {}, [
            React.createElement('th', { 
              style: { padding: '12px', textAlign: 'left', borderBottom: '1px solid #e5e7eb', cursor: 'pointer' },
              onClick: handleSelectAll,
              key: 'select-all'
            }, [
              React.createElement('input', {
                type: 'checkbox',
                checked: selectedUsers.length === filteredUsers.length && filteredUsers.length > 0,
                onChange: handleSelectAll,
                style: { cursor: 'pointer' },
                key: 'cb'
              }),
              React.createElement('span', { style: { marginLeft: '8px', fontSize: '13px', fontWeight: 600 }, key: 'label' }, 'Chọn tất cả')
            ]),
            React.createElement('th', { style: { padding: '12px', textAlign: 'left', borderBottom: '1px solid #e5e7eb', fontSize: '13px', fontWeight: 600, color: '#374151' }, key: 'name' }, 'Tên'),
            React.createElement('th', { style: { padding: '12px', textAlign: 'left', borderBottom: '1px solid #e5e7eb', fontSize: '13px', fontWeight: 600, color: '#374151' }, key: 'email' }, 'Email'),
            React.createElement('th', { style: { padding: '12px', textAlign: 'center', borderBottom: '1px solid #e5e7eb', fontSize: '13px', fontWeight: 600, color: '#374151' }, key: 'admin' }, 'Admin')
          ])
        ),
        React.createElement('tbody', { key: 'tbody' },
          filteredUsers.length === 0
            ? React.createElement('tr', { key: 'empty' },
                React.createElement('td', { colSpan: 4, style: { padding: '20px', textAlign: 'center', color: '#9ca3af' } },
                  'Không tìm thấy user nào'
                )
              )
            : filteredUsers.map((user, idx) => 
                React.createElement('tr', { 
                  key: idx,
                  style: { 
                    background: selectedUsers.includes(user.email) ? '#eff6ff' : 'white',
                    cursor: 'pointer'
                  },
                  onClick: () => handleCheckbox(user.email)
                }, [
                  React.createElement('td', { style: { padding: '12px', borderBottom: '1px solid #e5e7eb' }, key: 'cb' },
                    React.createElement('input', {
                      type: 'checkbox',
                      checked: selectedUsers.includes(user.email),
                      onChange: () => handleCheckbox(user.email),
                      style: { cursor: 'pointer' }
                    })
                  ),
                  React.createElement('td', { style: { padding: '12px', borderBottom: '1px solid #e5e7eb', fontWeight: 500, fontSize: '14px' }, key: 'name' },
                    (user.name || user.email.split('@')[0]) + (user.is_admin ? ' 👑' : '')
                  ),
                  React.createElement('td', { style: { padding: '12px', borderBottom: '1px solid #e5e7eb', fontSize: '13px', color: '#6b7280' }, key: 'email' },
                    user.email
                  ),
                  React.createElement('td', { style: { padding: '12px', borderBottom: '1px solid #e5e7eb', textAlign: 'center' }, key: 'admin' },
                    user.is_admin ? React.createElement('span', { style: { color: '#10b981', fontSize: '16px' } }, '✓') : '-'
                  )
                ])
              )
        )
      ])
    ),

    // Actions
    React.createElement('div', { style: { display: 'flex', gap: '10px', justifyContent: 'flex-end' }, key: 'actions' }, [
      React.createElement('button', {
        onClick: () => setSelectedUsers([]),
        style: {
          padding: '10px 20px',
          background: '#e5e7eb',
          color: '#374151',
          border: 'none',
          borderRadius: '6px',
          cursor: 'pointer',
          fontSize: '14px',
          fontWeight: 500
        },
        key: 'clear'
      }, '🗑️ Xóa chọn'),
      React.createElement('button', {
        onClick: handleConfirm,
        disabled: selectedUsers.length === 0 || isLoading,
        style: {
          padding: '10px 20px',
          background: (selectedUsers.length === 0 || isLoading) ? '#d1d5db' : '#3b82f6',
          color: 'white',
          border: 'none',
          borderRadius: '6px',
          cursor: (selectedUsers.length === 0 || isLoading) ? 'not-allowed' : 'pointer',
          fontSize: '14px',
          fontWeight: 500
        },
        key: 'confirm'
      }, isLoading ? '⏳ Đang tải...' : `💾 Xác nhận (${selectedUsers.length})`)
    ]),
    
    // Task Popup Modal
    taskData && React.createElement('div', {
      style: {
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: 'rgba(0,0,0,0.5)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999
      },
      onClick: () => setTaskData(null),
      key: 'task-modal'
    }, 
      React.createElement('div', {
        style: {
          background: 'white',
          borderRadius: '12px',
          padding: '24px',
          maxWidth: '1200px',
          width: '90vw',
          maxHeight: '80vh',
          overflow: 'auto',
          position: 'relative'
        },
        onClick: (e) => e.stopPropagation()
      }, [
        // Header
        React.createElement('div', {
          style: {
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '20px',
            borderBottom: '2px solid #e5e7eb',
            paddingBottom: '15px'
          },
          key: 'header'
        }, [
          React.createElement('h2', {
            style: { margin: 0, color: '#1f2937', fontSize: '24px' },
            key: 'title'
          }, `📋 Công việc giao cho ${taskData.userName}`),
          React.createElement('button', {
            onClick: () => setTaskData(null),
            style: {
              background: '#ef4444',
              color: 'white',
              border: 'none',
              borderRadius: '6px',
              padding: '8px 16px',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: 600
            },
            key: 'close'
          }, '✕ Đóng')
        ]),
        
        // Task List or Empty Message
        taskData.tasks.length === 0
          ? React.createElement('div', {
              style: {
                textAlign: 'center',
                padding: '40px',
                color: '#6b7280',
                fontSize: '16px'
              },
              key: 'empty'
            }, taskData.message || `📭 Chưa có công việc nào`)
          : React.createElement('div', { key: 'tasks' }, [
              React.createElement('p', {
                style: { 
                  marginBottom: '15px', 
                  color: '#4b5563', 
                  fontSize: '15px',
                  fontWeight: 500
                },
                key: 'count'
              }, `Tổng: ${taskData.tasks.length} công việc`),
              
              React.createElement('div', {
                style: { display: 'grid', gap: '12px' },
                key: 'list'
              },
                taskData.tasks.map((task, idx) =>
                  React.createElement('div', {
                    key: idx,
                    style: {
                      background: '#f9fafb',
                      padding: '16px',
                      borderRadius: '8px',
                      borderLeft: `4px solid ${
                        task.priority === 'high' ? '#ef4444' : 
                        task.priority === 'medium' ? '#f59e0b' : '#10b981'
                      }`,
                      transition: 'all 0.2s',
                      cursor: 'pointer'
                    },
                    onMouseEnter: (e) => { e.currentTarget.style.background = '#f3f4f6'; },
                    onMouseLeave: (e) => { e.currentTarget.style.background = '#f9fafb'; }
                  }, [
                    React.createElement('div', {
                      style: {
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        marginBottom: '8px'
                      },
                      key: 'top'
                    }, [
                      React.createElement('h3', {
                        style: { 
                          margin: 0, 
                          fontSize: '16px', 
                          fontWeight: 600,
                          color: '#1f2937',
                          flex: 1
                        },
                        key: 'title'
                      }, task.title),
                      task.is_completed && React.createElement('span', {
                        style: {
                          background: '#10b981',
                          color: 'white',
                          padding: '4px 12px',
                          borderRadius: '12px',
                          fontSize: '12px',
                          fontWeight: 600
                        },
                        key: 'completed'
                      }, '✓ Hoàn thành')
                    ]),
                    
                    task.description && React.createElement('p', {
                      style: {
                        margin: '8px 0',
                        fontSize: '14px',
                        color: '#6b7280',
                        lineHeight: '1.5'
                      },
                      key: 'desc'
                    }, task.description),
                    
                    React.createElement('div', {
                      style: {
                        display: 'flex',
                        gap: '15px',
                        flexWrap: 'wrap',
                        marginTop: '10px',
                        fontSize: '13px',
                        color: '#9ca3af'
                      },
                      key: 'meta'
                    }, [
                      task.due_date && React.createElement('span', { key: 'due' }, 
                        `📅 ${task.due_date}`
                      ),
                      React.createElement('span', { 
                        key: 'priority',
                        style: {
                          color: task.priority === 'high' ? '#ef4444' : 
                                 task.priority === 'medium' ? '#f59e0b' : '#10b981',
                          fontWeight: 600
                        }
                      }, `⚡ ${task.priority}`),
                      task.tags && task.tags.length > 0 && React.createElement('span', { key: 'tags' },
                        `🏷️ ${task.tags.join(', ')}`
                      )
                    ])
                  ])
                )
              )
            ])
      ])
    )
  ]);
}
