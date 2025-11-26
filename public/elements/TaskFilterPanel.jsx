// TaskFilterPanel.jsx - User Selection + Filters for TaskGrid
export default function TaskFilterPanel() {
  const data = props || {};
  const currentUserEmail = data.userEmail || "";
  const allUsers = Array.isArray(data.users) ? data.users : [];
  const preselectedUsers = Array.isArray(data.preselectedUsers) ? data.preselectedUsers : [];
  const onFilterChange = data.onFilterChange || (() => {});
  const context = data.context || "filter"; // "task" = creating task, "filter" = viewing tasks
  const pendingTask = data.pendingTask || null; // Pending task info for creation
  
  // State
  const [selectedUsers, setSelectedUsers] = React.useState(preselectedUsers);
  const [userSearchQuery, setUserSearchQuery] = React.useState('');
  const [hasAutoApplied, setHasAutoApplied] = React.useState(false);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [submitResult, setSubmitResult] = React.useState(null);

  const dispatchTaskEvent = React.useCallback((eventName, detail) => {
    if (typeof window === 'undefined') return;
    setTimeout(() => {
      window.dispatchEvent(detail ? new CustomEvent(eventName, { detail }) : new CustomEvent(eventName));
    }, 0);
  }, []);

  const applyFilterForUsers = React.useCallback(async (usersToApply) => {
    if (!Array.isArray(usersToApply) || usersToApply.length === 0) {
      dispatchTaskEvent('taskFilterReset');
      return;
    }

    try {
      // Gọi trực tiếp đến API server
      const response = await fetch('http://127.0.0.1:8001/api/filter-user-tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selected_emails: usersToApply.map(u => u.email),
          current_user_email: currentUserEmail
        })
      });

      if (response.ok) {
        const result = await response.json();
        if (result.success) {
          dispatchTaskEvent('taskFilterApplied', {
            tasks: result.tasks,
            selectedUsers: usersToApply,
            assignedTo: usersToApply.map(u => u.email).join(', '),
            assignedToName: usersToApply.map(u => u.name || u.email.split('@')[0]).join(', ')
          });
        }
      }
    } catch (err) {
      console.error('[TaskFilterPanel] Error:', err);
    }
  }, [currentUserEmail, dispatchTaskEvent]);

  // Auto-apply filter when component mounts with preselected users
  React.useEffect(() => {
    if (preselectedUsers.length === 1 && !hasAutoApplied) {
      setSelectedUsers(preselectedUsers);
      setHasAutoApplied(true);
      applyFilterForUsers(preselectedUsers);
    } else if (preselectedUsers.length !== 1 && hasAutoApplied) {
      setHasAutoApplied(false);
    }
  }, [preselectedUsers, hasAutoApplied, applyFilterForUsers]);

  // Filter users by search
  const filteredUsers = allUsers.filter(user => {
    if (!userSearchQuery) return true;
    const query = userSearchQuery.toLowerCase();
    const name = (user.name || '').toLowerCase();
    const email = (user.email || '').toLowerCase();
    return name.includes(query) || email.includes(query);
  });

  // Handle user toggle
  const handleUserToggle = async (user) => {
    const isSelected = selectedUsers.some(u => u.email === user.email);
    let newSelected;
    
    if (isSelected) {
      newSelected = selectedUsers.filter(u => u.email !== user.email);
    } else {
      newSelected = [...selectedUsers, user];
    }
    
    setSelectedUsers(newSelected);
    
    // Auto-apply only in "filter" context (viewing tasks)
    if (context === "filter") {
      applyFilterForUsers(newSelected);
    }
  };

  // Handle confirm button (for "task" context - creating task)
  const handleConfirm = async () => {
    if (selectedUsers.length === 0) {
      alert('⚠️ Vui lòng chọn ít nhất 1 người');
      return;
    }

    const selectedEmails = selectedUsers.map(u => u.email).join(',');
    const selectedNames = selectedUsers.map(u => u.name || u.email.split('@')[0]).join(', ');
    
    console.log('[TaskFilterPanel] Confirming selection:', selectedEmails);
    console.log('[TaskFilterPanel] Pending task:', pendingTask);
    
    // Nếu có pendingTask - gọi API để tạo task trực tiếp
    if (pendingTask && pendingTask.title) {
      setIsSubmitting(true);
      setSubmitResult(null);
      
      try {
        // Gọi trực tiếp đến API server
        console.log('[TaskFilterPanel] Calling API: http://127.0.0.1:8001/api/create-task-with-users');
        
        const response = await fetch('http://127.0.0.1:8001/api/create-task-with-users', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: pendingTask.title,
            due_date: pendingTask.due_date || '',
            description: pendingTask.description || '',
            priority: pendingTask.priority || 'medium',
            tags: pendingTask.tags || '',
            assigned_emails: selectedEmails,
            created_by: currentUserEmail
          })
        });
        
        // Check if response is ok before parsing JSON
        if (!response.ok) {
          const errorText = await response.text();
          console.error('[TaskFilterPanel] API error:', response.status, errorText);
          setSubmitResult({ success: false, message: `❌ Lỗi server (${response.status}): ${errorText.substring(0, 100)}` });
          return;
        }
        
        const result = await response.json();
        console.log('[TaskFilterPanel] Create task result:', result);
        
        if (result.success) {
          setSubmitResult({ success: true, message: result.message });
          // Dispatch event để app.py có thể cập nhật UI nếu cần
          window.dispatchEvent(new CustomEvent('taskCreated', { 
            detail: { 
              taskId: result.task_id, 
              title: pendingTask.title,
              assignedTo: selectedEmails
            } 
          }));
        } else {
          setSubmitResult({ success: false, message: result.message || 'Lỗi không xác định' });
        }
      } catch (err) {
        console.error('[TaskFilterPanel] Error creating task:', err);
        // More detailed error message
        let errorMsg = err.message;
        if (err.message === 'Failed to fetch') {
          errorMsg = 'Không thể kết nối đến API server. Kiểm tra xem API server có đang chạy không.';
        }
        setSubmitResult({ success: false, message: `❌ Lỗi: ${errorMsg}` });
      } finally {
        setIsSubmitting(false);
      }
      return;
    }
    
    // Nếu chỉ 1 người và không có pendingTask - click button "✓ [Name]" trực tiếp
    if (selectedUsers.length === 1) {
      setTimeout(() => {
        const allButtons = document.querySelectorAll('button');
        const selectedName = selectedUsers[0].name || selectedUsers[0].email.split('@')[0];
        for (const btn of allButtons) {
          const btnText = btn.textContent || '';
          if (btnText.includes('✓') && btnText.toLowerCase().includes(selectedName.toLowerCase())) {
            console.log('[TaskFilterPanel] Clicking single user button');
            btn.click();
            return;
          }
        }
        alert(`⚠️ Vui lòng click nút "✓ ${selectedName}" bên dưới.`);
      }, 50);
      return;
    }
    
    // Fallback: Hiển thị thông báo
    alert(`✅ Đã chọn ${selectedUsers.length} người: ${selectedNames}\n\nVui lòng tạo lại task với thông tin đầy đủ.`);
  };

  return React.createElement('div', { style: { width: '100%', background: 'white', borderRadius: '12px', padding: '20px', boxShadow: '0 1px 3px rgba(0,0,0,0.1)', marginBottom: '20px' } }, [
    // Styles
    React.createElement('style', { key: 'styles' }, `
      .tfp-title { margin: 0 0 15px 0; fontSize: 18px; color: #1f2937; fontWeight: 600; }
      .tfp-user-item {
        display: flex;
        align-items: center;
        padding: 10px;
        border-radius: 6px;
        margin-bottom: 6px;
        cursor: pointer;
        transition: all 0.2s;
        border: 1px solid #e5e7eb;
      }
      .tfp-user-item:hover { background: #f3f4f6; }
      .tfp-user-item.selected { background: #dbeafe; border-color: #3b82f6; }
      .tfp-checkbox {
        width: 18px;
        height: 18px;
        margin-right: 10px;
        cursor: pointer;
      }
      .tfp-filter-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-top: 20px; }
      .tfp-filter-group { display: flex; flex-direction: column; }
      .tfp-label { display: block; font-size: 13px; font-weight: 600; color: #374151; margin-bottom: 6px; }
      .tfp-input {
        width: 100%;
        padding: 8px 12px;
        border: 1px solid #d1d5db;
        border-radius: 6px;
        font-size: 14px;
        box-sizing: border-box;
      }
      .tfp-btn {
        padding: 10px 20px;
        border: none;
        border-radius: 6px;
        cursor: pointer;
        font-size: 14px;
        font-weight: 600;
        transition: all 0.2s;
        margin-right: 10px;
      }
      .tfp-btn-primary { background: #3b82f6; color: white; }
      .tfp-btn-primary:hover { background: #2563eb; }
      .tfp-btn-primary:disabled { background: #9ca3af; cursor: not-allowed; }
      .tfp-btn-secondary { background: #6b7280; color: white; }
      .tfp-btn-secondary:hover { background: #4b5563; }
      .tfp-task-info { background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 8px; padding: 12px; margin-bottom: 15px; }
      .tfp-result { padding: 12px; border-radius: 8px; margin-top: 15px; }
      .tfp-result-success { background: #d1fae5; border: 1px solid #6ee7b7; color: #065f46; }
      .tfp-result-error { background: #fee2e2; border: 1px solid #fca5a5; color: #991b1b; }
    `),
    
    React.createElement('h2', { className: 'tfp-title', key: 'title' }, 
      context === 'task' ? '👥 Chọn người nhận công việc' : '🔍 Chọn người dùng để xem công việc'
    ),
    
    // Pending Task Info (only show in task context)
    context === 'task' && pendingTask && React.createElement('div', {
      key: 'pending-task-info',
      className: 'tfp-task-info'
    }, [
      React.createElement('div', { key: 'task-title', style: { fontWeight: 600, marginBottom: '5px' } }, 
        `📋 Công việc: ${pendingTask.title}`
      ),
      pendingTask.due_date && React.createElement('div', { key: 'task-due', style: { fontSize: '13px', color: '#0369a1' } }, 
        `⏰ Hạn: ${pendingTask.due_date}`
      ),
      pendingTask.description && React.createElement('div', { key: 'task-desc', style: { fontSize: '13px', color: '#6b7280', marginTop: '5px' } }, 
        `📝 ${pendingTask.description}`
      )
    ]),
    
    // Submit Result
    submitResult && React.createElement('div', {
      key: 'submit-result',
      className: `tfp-result ${submitResult.success ? 'tfp-result-success' : 'tfp-result-error'}`
    }, submitResult.message),
    
    // Selected count badge
    selectedUsers.length > 0 && React.createElement('div', {
      key: 'selected-badge',
      style: {
        display: 'inline-block',
        padding: '6px 12px',
        background: '#3b82f6',
        color: 'white',
        borderRadius: '6px',
        fontSize: '13px',
        fontWeight: 600,
        marginBottom: '10px'
      }
    }, `✓ Đã chọn: ${selectedUsers.length} người`),
    
    // User Search
    React.createElement('input', {
      type: 'text',
      className: 'tfp-input',
      placeholder: '🔍 Tìm user theo tên hoặc email...',
      value: userSearchQuery,
      onChange: (e) => setUserSearchQuery(e.target.value),
      style: { marginBottom: '10px' },
      key: 'user-search'
    }),
    
    // User List
    React.createElement('div', { 
      style: { maxHeight: '300px', overflow: 'auto', border: '1px solid #e5e7eb', borderRadius: '8px', padding: '10px' },
      key: 'user-list'
    },
      filteredUsers.length === 0
        ? React.createElement('p', { style: { color: '#9ca3af', textAlign: 'center', margin: '20px 0' } }, 'Không tìm thấy user')
        : filteredUsers.map((user, idx) =>
            React.createElement('div', {
              key: idx,
              className: `tfp-user-item ${selectedUsers.some(u => u.email === user.email) ? 'selected' : ''}`,
              onClick: () => handleUserToggle(user)
            }, [
              React.createElement('input', {
                type: 'checkbox',
                className: 'tfp-checkbox',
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
    
    // Confirm button (only show in "task" context and not submitted yet)
    context === 'task' && !submitResult?.success && React.createElement('div', {
      key: 'confirm-button-container',
      style: { marginTop: '15px', display: 'flex', justifyContent: 'flex-end', gap: '10px' }
    }, [
      React.createElement('button', {
        key: 'confirm-btn',
        className: 'tfp-btn tfp-btn-primary',
        onClick: handleConfirm,
        disabled: selectedUsers.length === 0 || isSubmitting,
        style: { minWidth: '150px' }
      }, isSubmitting ? '⏳ Đang tạo...' : `✅ Xác nhận (${selectedUsers.length} người)`)
    ])
  ]);
}
