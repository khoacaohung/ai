// TaskGrid.jsx - Custom Element cho quản lý task với edit popup
export default function TaskGrid() {
  const data = props || {};
  const title = data.title || "📋 Danh sách công việc";
  const stats = data.stats || {};
  const initialTasks = Array.isArray(data.tasks) ? data.tasks : [];
  const [tasks, setTasks] = React.useState(initialTasks);
  const [editModal, setEditModal] = React.useState(null);
  const [editForm, setEditForm] = React.useState({});
  const [allUsers, setAllUsers] = React.useState([]);
  const [userSearch, setUserSearch] = React.useState('');
  const [activeFormTab, setActiveFormTab] = React.useState('general');

  // API Base URL - use prop or fallback to relative path (for nginx proxy)
  const apiBaseUrl = data.apiBaseUrl || '';

  // Filter states
  const [showFilters, setShowFilters] = React.useState(false);
  const [filterTaskSearch, setFilterTaskSearch] = React.useState('');
  const [filterFromDate, setFilterFromDate] = React.useState('');
  const [filterToDate, setFilterToDate] = React.useState('');
  const [filterCreatedBy, setFilterCreatedBy] = React.useState('');
  const [filterAssignedTo, setFilterAssignedTo] = React.useState([]); // Changed to array for multi-select
  const [filterAssignedToSearch, setFilterAssignedToSearch] = React.useState(''); // Search for assigned to filter
  const [filterPriority, setFilterPriority] = React.useState('');
  const [filterStatus, setFilterStatus] = React.useState('');

  const formTabs = [
    { id: 'general', label: 'Thông tin' },
    { id: 'assign', label: 'Giao việc' },
    { id: 'recurrence', label: 'Lặp lại' }
  ];

  // Helper: Convert dd/mm/yyyy HH:MM to datetime-local format (yyyy-MM-ddTHH:mm)
  const convertToDatetimeLocal = (dateStr) => {
    if (!dateStr) return '';
    // Check if already in dd/mm/yyyy format
    const ddmmyyyyPattern = /(\d{2})\/(\d{2})\/(\d{4})\s+(\d{2}):(\d{2})/;
    const match = dateStr.match(ddmmyyyyPattern);
    if (match) {
      const [_, day, month, year, hour, minute] = match;
      return `${year}-${month}-${day}T${hour}:${minute}`;
    }
    // Fallback for other formats
    return dateStr.replace(' ', 'T').substring(0, 16);
  };

  // Helper: Convert datetime-local to dd/mm/yyyy HH:MM format
  const convertFromDatetimeLocal = (dateStr) => {
    if (!dateStr) return null;
    const [date, time] = dateStr.split('T');
    const [year, month, day] = date.split('-');
    return `${day}/${month}/${year} ${time}:00`;
  };

  // Load users on mount
  React.useEffect(() => {
    fetch(`${apiBaseUrl}/api/get-users`)
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          setAllUsers(data.users);
        }
      })
      .catch(err => console.error('Failed to load users:', err));
  }, [apiBaseUrl]);

  // Listen for filter events from TaskFilterPanel
  React.useEffect(() => {
    const handleFilterApplied = (event) => {
      const { tasks: newTasks, selectedUsers } = event.detail;
      // Update tasks
      if (newTasks) {
        setTasks(newTasks);
      }
      // Always sync filterAssignedTo with selectedUsers
      if (selectedUsers) {
        setFilterAssignedTo(selectedUsers.map(u => u.email));
      } else {
        setFilterAssignedTo([]);
      }
    };

    const handleFilterReset = () => {
      // Reset to initial tasks
      setTasks(initialTasks);
      setFilterAssignedTo([]);
      setFilterTaskSearch('');
      setFilterFromDate('');
      setFilterToDate('');
      setFilterCreatedBy('');
      setFilterPriority('');
      setFilterStatus('');
    };

    window.addEventListener('taskFilterApplied', handleFilterApplied);
    window.addEventListener('taskFilterReset', handleFilterReset);

    return () => {
      window.removeEventListener('taskFilterApplied', handleFilterApplied);
      window.removeEventListener('taskFilterReset', handleFilterReset);
    };
  }, [initialTasks]);

  const priorityColors = {
    high: '#ef4444',
    medium: '#f59e0b',
    low: '#10b981'
  };

  // Apply filters to tasks
  const filteredTasks = tasks.filter(task => {
    // Task search
    if (filterTaskSearch) {
      const query = filterTaskSearch.toLowerCase();
      const title = (task.title || '').toLowerCase();
      const desc = (task.description || '').toLowerCase();
      if (!title.includes(query) && !desc.includes(query)) return false;
    }

    // Date range
    if (filterFromDate && task.due_date) {
      if (task.due_date < filterFromDate) return false;
    }
    if (filterToDate && task.due_date) {
      if (task.due_date > filterToDate) return false;
    }

    // Created by
    if (filterCreatedBy && task.assigned_by !== filterCreatedBy) return false;

    // Assigned to - check if any selected email is in task's assigned list
    if (filterAssignedTo && filterAssignedTo.length > 0) {
      const assignedEmails = task.assigned_to ? task.assigned_to.split(',').map(e => e.trim()) : [];
      const hasMatch = filterAssignedTo.some(selectedEmail => assignedEmails.includes(selectedEmail));
      if (!hasMatch) return false;
    }

    // Priority
    if (filterPriority && task.priority !== filterPriority) return false;

    // Status - Hỗ trợ các status mới: pending_acceptance, in_progress, completed, pending
    if (filterStatus) {
      const taskStatus = task.status || (task.is_completed ? 'completed' : 'pending');

      if (filterStatus === 'completed' && taskStatus !== 'completed' && !task.is_completed) return false;
      if (filterStatus === 'pending_acceptance' && taskStatus !== 'pending_acceptance') return false;
      if (filterStatus === 'in_progress' && taskStatus !== 'in_progress') return false;
      if (filterStatus === 'pending' && taskStatus !== 'pending' && !['pending_acceptance', 'in_progress'].includes(taskStatus)) return false;
      if (filterStatus === 'not_completed' && (taskStatus === 'completed' || task.is_completed)) return false;
    }

    return true;
  });

  // Reset all filters
  const handleResetFilters = () => {
    setFilterTaskSearch('');
    setFilterFromDate('');
    setFilterToDate('');
    setFilterCreatedBy('');
    setFilterAssignedTo([]);
    setFilterPriority('');
    setFilterStatus('');
  };

  const handleComplete = async (task, e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm(`Đánh dấu hoàn thành: "${task.title}"?`)) return;

    try {
      const res = await fetch(`${apiBaseUrl}/api/complete-task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_id: task.id,
          user_email: task.user_email || 'default@local'
        })
      });

      if (res.ok) {
        setTasks(prev => prev.map(t => (
          t.id === task.id ? { ...t, status: 'completed', is_completed: 1 } : t
        )));
        alert('✅ Đã đánh dấu hoàn thành!');
      } else {
        alert('⚠️ Lỗi khi cập nhật trạng thái');
      }
    } catch (err) {
      console.error('complete-task error:', err);
      alert('❌ Không thể kết nối server');
    }
  };

  const handleAcknowledge = async (task, e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm(`Xác nhận nhận task: "${task.title}"?\n\nSau khi xác nhận, task sẽ chuyển sang trạng thái "Đang thực hiện".`)) return;

    try {
      // Sử dụng currentUserEmail từ props (người đang đăng nhập)
      // Không dùng task.user_email vì đó là người tạo task, không phải người nhận
      const currentUserEmail = data.currentUserEmail || 'default@local';

      const res = await fetch(`${apiBaseUrl}/api/acknowledge-task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_id: task.id,
          user_email: currentUserEmail
        })
      });

      if (res.ok) {
        // Cập nhật acknowledgments VÀ status trong task
        setTasks(prev => prev.map(t => {
          if (t.id === task.id) {
            const acks = t.acknowledgments || [];
            const existingAckIndex = acks.findIndex(a => a.user_email === currentUserEmail);

            if (existingAckIndex >= 0) {
              acks[existingAckIndex] = { ...acks[existingAckIndex], acknowledged: 1, acknowledged_at: new Date().toISOString() };
            } else {
              acks.push({ user_email: currentUserEmail, acknowledged: 1, acknowledged_at: new Date().toISOString() });
            }

            // Cập nhật status sang 'in_progress'
            return {
              ...t,
              acknowledgments: acks,
              status: 'in_progress'  // QUAN TRỌNG: Cập nhật status
            };
          }
          return t;
        }));
        alert('✅ Đã xác nhận nhận task! Task đã chuyển sang trạng thái "Đang thực hiện".');
      } else {
        alert('⚠️ Lỗi khi xác nhận');
      }
    } catch (err) {
      console.error('acknowledge-task error:', err);
      alert('❌ Không thể kết nối server');
    }
  };

  const handleDelete = async (task, e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm(`Xóa công việc: "${task.title}"?`)) return;

    try {
      // Gửi assigned_by nếu có (người tạo task), fallback về user_email
      const deleteUserEmail = task.assigned_by || task.user_email || 'default@local';

      const res = await fetch(`${apiBaseUrl}/api/delete-task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_id: task.id,
          user_email: deleteUserEmail
        })
      });

      if (res.ok) {
        const result = await res.json();
        if (result.success) {
          setTasks(prev => prev.filter(t => t.id !== task.id));
          alert('🗑️ Đã xóa!');
        } else {
          alert(`⚠️ ${result.message || 'Lỗi khi xóa'}`);
        }
      } else {
        alert('⚠️ Lỗi khi xóa');
      }
    } catch (err) {
      console.error('delete-task error:', err);
      alert('❌ Không thể kết nối server');
    }
  };

  const openEditModal = (task, e) => {
    e.preventDefault();
    e.stopPropagation();

    // Parse recurrence_rule
    let recurrence = { freq: 'once', interval: 1, byday: [], bymonthday: [], type: 'repeat', count: '', until: '' };

    // Handle recurrence_rule
    if (task.recurrence_rule) {
      const rule = task.recurrence_rule.toUpperCase();

      // If rule is 'ONCE' or 'once', keep default 'once' freq
      if (rule === 'ONCE') {
        recurrence.freq = 'once';
        recurrence.type = 'repeat'; // Default type for 'once'
      } else {
        // Parse RRULE format
        const parts = rule.split(';');
        parts.forEach(part => {
          if (part.includes('TYPE:')) {
            const type = part.split(':')[1];
            recurrence.type = type.toLowerCase();
          }
          else if (part.includes('FREQ=')) {
            const freq = part.split('=')[1];
            recurrence.freq = freq.toLowerCase();
          }
          else if (part.includes('INTERVAL=')) {
            recurrence.interval = parseInt(part.split('=')[1]) || 1;
          }
          else if (part.includes('BYDAY=')) {
            const days = part.split('=')[1].split(',');
            recurrence.byday = days;
          }
          else if (part.includes('COUNT=')) {
            recurrence.count = part.split('=')[1];
          }
          else if (part.includes('UNTIL=')) {
            recurrence.until = part.split('=')[1];
          }
        });
      }
    }

    setEditForm({
      task_id: task.id,
      title: task.title,
      description: task.description || '',
      due_date: task.due_date ? convertToDatetimeLocal(task.due_date) : '', // Format for datetime-local
      priority: task.priority || 'medium',
      tags: (task.tags || []).join(', '),
      assigned_to: task.assigned_to ? task.assigned_to.split(',').map(e => e.trim()).filter(Boolean) : [], // Multi-select array
      recurrence_type: recurrence.type,
      recurrence_freq: recurrence.freq,
      recurrence_interval: recurrence.interval,
      recurrence_byday: recurrence.byday,
      recurrence_count: recurrence.count,
      recurrence_until: recurrence.until,
      acknowledgments: task.acknowledgments || []
    });
    setUserSearch(''); // Reset search

    // Fetch acknowledgment status for assigned users
    if (task.assigned_to) {
      fetch(`${apiBaseUrl}/api/task-acknowledgments/${task.id}`)
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            setEditForm(prev => {
              const selectionSet = new Set(prev.assigned_to || []);
              const acknowledgments = (data.acknowledgments || []).filter(ack => selectionSet.has(ack.user_email));
              return {
                ...prev,
                acknowledgments
              };
            });
          }
        })
        .catch(err => console.error('Error fetching acknowledgments:', err));
    }

    setEditModal(task);
  };

  const toggleUserSelection = (email) => {
    setEditForm(prev => {
      const current = prev.assigned_to || [];
      const newSelection = current.includes(email)
        ? current.filter(e => e !== email)
        : [...current, email];
      const normalizedSelection = newSelection.map(item => item.trim()).filter(Boolean);
      const selectionSet = new Set(normalizedSelection);
      const filteredAcks = (prev.acknowledgments || []).filter(ack => selectionSet.has(ack.user_email));
      return {
        ...prev,
        assigned_to: normalizedSelection,
        acknowledgments: filteredAcks
      };
    });
  };

  const removeUser = (email) => {
    setEditForm(prev => {
      const newSelection = (prev.assigned_to || []).filter(e => e !== email);
      const normalizedSelection = newSelection.map(item => item.trim()).filter(Boolean);
      const selectionSet = new Set(normalizedSelection);
      const filteredAcks = (prev.acknowledgments || []).filter(ack => selectionSet.has(ack.user_email));
      return {
        ...prev,
        assigned_to: normalizedSelection,
        acknowledgments: filteredAcks
      };
    });
  };

  const filteredUsers = allUsers.filter(user => {
    const searchLower = userSearch.toLowerCase();
    return user.name.toLowerCase().includes(searchLower) ||
      user.email.toLowerCase().includes(searchLower);
  });

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    console.log('📝 [handleEditSubmit] Starting...', editForm);

    // Build recurrence_rule
    let recurrence_rule = null;
    if (editForm.recurrence_freq !== 'once') {
      const parts = [];

      // Add type (repeat or remind)
      parts.push(`TYPE:${editForm.recurrence_type.toUpperCase()}`);

      parts.push(`FREQ=${editForm.recurrence_freq.toUpperCase()}`);

      if (editForm.recurrence_interval > 1) {
        parts.push(`INTERVAL=${editForm.recurrence_interval}`);
      }

      if (editForm.recurrence_freq === 'weekly' && editForm.recurrence_byday.length > 0) {
        parts.push(`BYDAY=${editForm.recurrence_byday.join(',')}`);
      }

      if (editForm.recurrence_count) {
        parts.push(`COUNT=${editForm.recurrence_count}`);
      } else if (editForm.recurrence_until) {
        parts.push(`UNTIL=${editForm.recurrence_until}`);
      }

      recurrence_rule = parts.join(';');
    } else {
      // freq = once, set recurrence_rule = 'once' hoặc null tuỳ nhu cầu
      recurrence_rule = 'once';
    }

    console.log('📝 [handleEditSubmit] recurrence_rule:', recurrence_rule);
    console.log('📝 [handleEditSubmit] apiBaseUrl:', apiBaseUrl);

    try {
      const assignedJoined = editForm.assigned_to && editForm.assigned_to.length
        ? editForm.assigned_to.map(e => e.trim()).filter(Boolean).join(',')
        : '';
      const assignedSet = new Set((editForm.assigned_to || []).map(e => e.trim()).filter(Boolean));
      const currentUserEmail = data.currentUserEmail || 'default@local';

      console.log('📝 [handleEditSubmit] Calling API with:', {
        task_id: editForm.task_id,
        user_email: currentUserEmail,
        recurrence_rule: recurrence_rule
      });

      const res = await fetch(`${apiBaseUrl}/api/edit-task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_id: editForm.task_id,
          user_email: currentUserEmail,
          title: editForm.title,
          description: editForm.description,
          due_date: convertFromDatetimeLocal(editForm.due_date), // Convert back to dd/mm/yyyy format
          priority: editForm.priority,
          tags: editForm.tags.split(',').map(t => t.trim()).filter(t => t),
          assigned_to: assignedJoined,
          recurrence_rule: recurrence_rule
        })
      });

      console.log('📝 [handleEditSubmit] Response status:', res.status, res.ok);

      if (res.ok) {
        const result = await res.json();
        console.log('📝 [handleEditSubmit] Response data:', result);
        if (result.success) {
          // Update local state
          setTasks(prev => prev.map(t =>
            t.id === editForm.task_id ? {
              ...t,
              title: editForm.title,
              description: editForm.description,
              due_date: convertFromDatetimeLocal(editForm.due_date), // Convert back to dd/mm/yyyy format
              priority: editForm.priority,
              tags: editForm.tags.split(',').map(t => t.trim()).filter(t => t),
              assigned_to: assignedJoined,
              recurrence_rule: recurrence_rule,
              acknowledgments: (t.acknowledgments || []).filter(ack => assignedSet.has(ack.user_email))
            } : t
          ));
          setEditModal(null);
          alert('✅ Đã cập nhật!');
        } else {
          alert(`⚠️ ${result.message || 'Lỗi khi cập nhật'}`);
        }
      } else {
        console.log('📝 [handleEditSubmit] Response not ok:', res.status);
        alert('⚠️ Lỗi khi cập nhật');
      }
    } catch (err) {
      console.error('📝 [handleEditSubmit] Error:', err);
      alert('❌ Không thể kết nối server');
    }
  };

  return React.createElement('div', { style: { width: '100%', padding: '20px 0' } }, [
    React.createElement('style', { key: 's' }, `
      .tg-modal {
        background: rgba(255,255,255,0.65);
        border-radius: 20px;
        padding: 28px;
        max-width: 1000px;
        width: min(95vw, 1000px);
        max-height: 85vh;
        overflow-y: auto;
        box-shadow: 0 30px 80px rgba(15,23,42,0.35);
        backdrop-filter: blur(18px);
        border: 1px solid rgba(255,255,255,0.4);
      }
      .tg-modal-title {
        font-size: 20px;
        font-weight: 700;
        margin-bottom: 20px;
        color: #1f2937;
      }
      .tg-desktop-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 16px;
      }
      .tg-form-group {
        margin-bottom: 16px;
        background: rgba(255,255,255,0.55);
        border: 1px solid rgba(255,255,255,0.35);
        border-radius: 14px;
        padding: 12px 14px;
        backdrop-filter: blur(10px);
        box-shadow: 0 12px 35px rgba(148,163,184,0.18);
      }
      .tg-span-2 { grid-column: span 2; }
      .tg-span-3 { grid-column: span 3; }
      .tg-mobile-tabs { display: none; }
      @media (max-width: 1024px) {
        .tg-desktop-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
      @media (max-width: 768px) {
        .tg-desktop-grid { display: none; }
        .tg-mobile-tabs { display: block; }
        .tg-form-group { margin-bottom: 14px; }
      }
      .tg-tab-buttons {
        display: flex;
        gap: 8px;
        margin-bottom: 14px;
      }
      .tg-tab-button {
        flex: 1;
        padding: 10px;
        border-radius: 12px;
        border: 1px solid transparent;
        background: rgba(15,23,42,0.08);
        color: #1f2937;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.2s ease;
      }
      .tg-tab-button.active {
        background: rgba(59,130,246,0.2);
        border-color: rgba(59,130,246,0.45);
        color: #1d4ed8;
      }
      .tg-stats {
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 16px;
        margin-bottom: 24px;
      }
      .tg-stat-card {
        padding: 20px;
        border-radius: 16px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
      }
      .tg-stat-label {
        font-size: 13px;
        font-weight: 700;
        color: white;
        margin-bottom: 8px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
      }
      .tg-stat-value {
        font-size: 32px;
        font-weight: 700;
        color: white;
      }
      @media (max-width: 1024px) {
        .tg-stats {
          grid-template-columns: repeat(3, 1fr);
        }
      }
      @media (max-width: 768px) {
        .tg-stats {
          grid-template-columns: repeat(2, 1fr);
        }
      }
      .tg-table {
        border-collapse: collapse;
        background: white;
        border-radius: 12px;
        overflow: hidden;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        width: 100%;
      }
      .tg-table thead {
        background: #f3f4f6;
      }
      .tg-table th {
        padding: 12px;
        text-align: left;
        font-weight: 600;
        color: #374151;
        border-bottom: 2px solid #e5e7eb;
        font-size: 13px;
      }
      .tg-table td {
        padding: 12px;
        border-bottom: 1px solid #f3f4f6;
        font-size: 13px;
      }
      .tg-table tbody tr:hover {
        background: #f9fafb;
      }
      
      .tg-priority {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 12px;
        font-size: 11px;
        font-weight: 600;
        color: white;
      }
      .tg-tag {
        display: inline-block;
        padding: 3px 8px;
        margin: 2px;
        background: #e5e7eb;
        border-radius: 8px;
        font-size: 11px;
        color: #4b5563;
      }
      .tg-status-icon {
        font-size: 16px;
      }
      
      .tg-actions {
        display: flex;
        gap: 6px;
      }
      .tg-btn {
        padding: 6px 12px;
        font-size: 12px;
        border: none;
        border-radius: 6px;
        cursor: pointer;
        font-weight: 500;
        transition: all 0.2s;
      }
      .tg-btn-edit {
        background: #3b82f6;
        color: white;
      }
      .tg-btn-edit:hover { background: #2563eb; }
      .tg-btn-complete {
        background: #10b981;
        color: white;
      }
      .tg-btn-complete:hover { background: #059669; }
      .tg-btn-delete {
        background: #ef4444;
        color: white;
      }
      .tg-btn-delete:hover { background: #dc2626; }
      
      .tg-modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0,0,0,0.5);
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .tg-modal {
        background: white;
        border-radius: 12px;
        max-width: 1000px;
        width: 90%;
        max-height: 85vh;
        box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        display: flex;
        flex-direction: column;
        overflow: hidden;
      }
      .tg-modal-title {
        font-size: 20px;
        font-weight: 700;
        padding: 24px 24px 16px;
        color: #1f2937;
        border-bottom: 1px solid #e5e7eb;
        flex-shrink: 0;
      }
      .tg-modal-body {
        flex: 1;
        overflow-y: auto;
        padding: 20px 24px;
      }
      .tg-modal-footer {
        padding: 16px 24px;
        border-top: 1px solid #e5e7eb;
        background: #f9fafb;
        flex-shrink: 0;
      }
      .tg-form-row {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 16px;
      }
      @media (max-width: 768px) {
        .tg-form-row {
          grid-template-columns: 1fr;
        }
      }
      .tg-form-group {
        margin-bottom: 16px;
      }
      .tg-form-label {
        display: block;
        font-size: 13px;
        font-weight: 600;
        color: #374151;
        margin-bottom: 6px;
      }
      .tg-form-input {
        width: 100%;
        padding: 10px;
        border: 1px solid #d1d5db;
        border-radius: 8px;
        font-size: 14px;
        box-sizing: border-box;
      }
      .tg-form-input:focus {
        outline: none;
        border-color: #3b82f6;
      }
      .tg-form-select {
        width: 100%;
        padding: 10px;
        border: 1px solid #d1d5db;
        border-radius: 8px;
        font-size: 14px;
        box-sizing: border-box;
      }
      .tg-user-select-container {
        position: relative;
        width: 100%;
      }
      .tg-user-search {
        width: 100%;
        padding: 10px;
        border: 1px solid #d1d5db;
        border-radius: 8px 8px 0 0;
        font-size: 14px;
        box-sizing: border-box;
      }
      .tg-user-list {
        width: 100%;
        max-height: 160px;
        overflow-y: auto;
        border: 1px solid #d1d5db;
        border-top: none;
        border-radius: 0 0 8px 8px;
        background: white;
      }
      .tg-user-item {
        padding: 6px 10px;
        cursor: pointer;
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 13px;
        line-height: 1.4;
      }
      .tg-user-item:hover {
        background: #f3f4f6;
      }
      .tg-user-item input[type="checkbox"] {
        cursor: pointer;
      }
      .tg-selected-users {
        padding: 8px;
        margin-top: 8px;
        background: #f9fafb;
        border-radius: 6px;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        min-height: 40px;
      }
      .tg-user-tag {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 4px 8px;
        background: #3b82f6;
        color: white;
        border-radius: 4px;
        font-size: 12px;
      }
      .tg-user-tag-remove {
        cursor: pointer;
        font-weight: bold;
      }
      .tg-form-textarea {
        width: 100%;
        padding: 10px;
        border: 1px solid #d1d5db;
        border-radius: 8px;
        font-size: 14px;
        min-height: 80px;
        box-sizing: border-box;
        resize: vertical;
      }
      .tg-form-actions {
        display: flex;
        gap: 10px;
        justify-content: flex-end;
      }
      .tg-btn-save {
        flex: 1;
        padding: 12px;
        background: #3b82f6;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        cursor: pointer;
      }
      .tg-btn-save:hover { background: #2563eb; }
      .tg-btn-cancel {
        flex: 1;
        padding: 12px;
        background: #e5e7eb;
        color: #374151;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        cursor: pointer;
      }
      .tg-btn-cancel:hover { background: #d1d5db; }

      /* ========================================
         DARK MODE OVERRIDES
         ======================================== */
      
      /* Support both Chainlit .dark class AND data-theme attribute */
      body[data-theme="dark"] .tg-table,
      html.dark .tg-table {
        background: #2d2d2d !important;
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-table thead,
      html.dark .tg-table thead {
        background: linear-gradient(135deg, #1a1a1a 0%, #2d2d2d 100%) !important;
      }
      
      body[data-theme="dark"] .tg-table th,
      html.dark .tg-table th {
        color: #ffffff !important;
        border-bottom-color: #404040 !important;
      }
      
      body[data-theme="dark"] .tg-table td,
      html.dark .tg-table td {
        color: #e5e5e5 !important;
        border-bottom-color: #3a3a3a !important;
      }
      
      body[data-theme="dark"] .tg-table tbody tr:hover,
      html.dark .tg-table tbody tr:hover {
        background: linear-gradient(135deg, #3a3a3a 0%, #404040 100%) !important;
      }
      
      body[data-theme="dark"] .tg-modal-overlay,
      html.dark .tg-modal-overlay {
        background: rgba(0, 0, 0, 0.8) !important;
      }
      
      body[data-theme="dark"] .tg-modal,
      html.dark .tg-modal {
        background: rgba(45, 45, 45, 0.95) !important;
        border-color: #404040 !important;
      }
      
      body[data-theme="dark"] .tg-modal-title,
      html.dark .tg-modal-title {
        color: #ffffff !important;
        border-bottom-color: #404040 !important;
      }
      
      body[data-theme="dark"] .tg-modal-body,
      html.dark .tg-modal-body {
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-modal-footer,
      html.dark .tg-modal-footer {
        background: #1a1a1a !important;
        border-top-color: #404040 !important;
      }
      
      /* Tables INSIDE modals need specific dark mode styling */
      body[data-theme="dark"] .tg-modal-body .tg-table,
      html.dark .tg-modal-body .tg-table,
      body[data-theme="dark"] .tg-modal table,
      html.dark .tg-modal table {
        background: #2d2d2d !important;
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-modal-body .tg-table th,
      html.dark .tg-modal-body .tg-table th,
      body[data-theme="dark"] .tg-modal table th,
      html.dark .tg-modal table th {
        background: #1a1a1a !important;
        color: #ffffff !important;
        border-color: #404040 !important;
      }
      
      body[data-theme="dark"] .tg-modal-body .tg-table td,
      html.dark .tg-modal-body .tg-table td,
      body[data-theme="dark"] .tg-modal table td,
      html.dark .tg-modal table td {
        border-color: #404040 !important;
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-modal-body .tg-table tbody tr:hover,
      html.dark .tg-modal-body .tg-table tbody tr:hover,
      body[data-theme="dark"] .tg-modal table tbody tr:hover,
      html.dark .tg-modal table tbody tr:hover {
        background: #3a3a3a !important;
      }
      
      body[data-theme="dark"] .tg-form-group,
      html.dark .tg-form-group {
        background: rgba(45, 45, 45, 0.55) !important;
        border-color: rgba(64, 64, 64, 0.35) !important;
      }
      
      body[data-theme="dark"] .tg-form-label,
      html.dark .tg-form-label {
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-form-input,
      html.dark .tg-form-input,
      body[data-theme="dark"] .tg-form-select,
      html.dark .tg-form-select {
        background: #3a3a3a !important;
        color: #ffffff !important;
        border-color: #555555 !important;
      }
      
      body[data-theme="dark"] .tg-form-input::placeholder,
      html.dark .tg-form-input::placeholder {
        color: #999999 !important;
      }
      
      body[data-theme="dark"] .tg-form-input:focus,
      html.dark .tg-form-input:focus,
      body[data-theme="dark"] .tg-form-select:focus,
      html.dark .tg-form-select:focus {
        border-color: #3b82f6 !important;
      }
      
      body[data-theme="dark"] .tg-stat-card,
      html.dark .tg-stat-card {
        background: #2d2d2d !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5) !important;
      }
      
      body[data-theme="dark"] .tg-tab-button,
      html.dark .tg-tab-button {
        background: rgba(58, 58, 58, 0.6) !important;
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-tab-button.active,
      html.dark .tg-tab-button.active {
        background: rgba(59, 130, 246, 0.3) !important;
        border-color: rgba(59, 130, 246, 0.6) !important;
        color: #60a5fa !important;
      }
      
      body[data-theme="dark"] .tg-tag,
      html.dark .tg-tag {
        background: #404040 !important;
        color: #d1d5db !important;
      }
      
      body[data-theme="dark"] .tg-user-select-container,
      html.dark .tg-user-select-container {
        background: #2d2d2d !important;
        border-color: #404040 !important;
      }
      
      body[data-theme="dark"] .tg-user-search,
      html.dark .tg-user-search {
        background: #3a3a3a !important;
        color: #ffffff !important;
        border-color: #555555 !important;
      }
      
      body[data-theme="dark"] .tg-user-item,
      html.dark .tg-user-item {
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-user-item:hover,
      html.dark .tg-user-item:hover {
        background: #3a3a3a !important;
      }
      
      body[data-theme="dark"] .tg-selected-user,
      html.dark .tg-selected-user {
        background: #404040 !important;
        color: #e5e5e5 !important;
      }
      
      body[data-theme="dark"] .tg-loading-overlay,
      html.dark .tg-loading-overlay {
        background: rgba(0, 0, 0, 0.8) !important;
      }
      
      body[data-theme="dark"] .tg-spinner,
      html.dark .tg-spinner {
        border-color: #404040 !important;
        border-top-color: #3b82f6 !important;
      }
    `),

    // Title
    React.createElement('h3', {
      style: { fontSize: '22px', fontWeight: 700, marginBottom: '20px', color: '#1f2937' },
      key: 'title'
    }, title),

    // Filter Panel (collapsible)
    React.createElement('div', {
      style: {
        background: 'white',
        borderRadius: '12px',
        padding: '15px',
        marginBottom: '20px',
        border: '1px solid #e5e7eb',
        boxShadow: '0 1px 3px rgba(0,0,0,0.1)'
      },
      key: 'filters'
    }, [
      // Filter Toggle Button
      React.createElement('button', {
        onClick: () => setShowFilters(!showFilters),
        style: {
          width: '100%',
          padding: '10px',
          background: '#f3f4f6',
          border: 'none',
          borderRadius: '8px',
          cursor: 'pointer',
          fontWeight: 600,
          fontSize: '14px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        },
        key: 'toggle'
      }, [
        React.createElement('span', { key: 'text' }, '🔍 Bộ lọc'),
        React.createElement('span', { key: 'icon' }, showFilters ? '▼' : '▶')
      ]),

      // Filter Form (shown when showFilters is true)
      showFilters && React.createElement('div', {
        style: { marginTop: '15px' },
        key: 'form'
      }, [
        // Filter Grid
        React.createElement('div', {
          style: {
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '12px',
            marginBottom: '15px'
          },
          key: 'grid'
        }, [
          // Task Search
          React.createElement('div', { key: 'search' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Tìm task'),
            React.createElement('input', {
              type: 'text',
              placeholder: 'Tên task...',
              value: filterTaskSearch,
              onChange: (e) => setFilterTaskSearch(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            })
          ]),

          // From Date
          React.createElement('div', { key: 'from' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Từ ngày'),
            React.createElement('input', {
              type: 'date',
              value: filterFromDate,
              onChange: (e) => setFilterFromDate(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            })
          ]),

          // To Date
          React.createElement('div', { key: 'to' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Đến ngày'),
            React.createElement('input', {
              type: 'date',
              value: filterToDate,
              onChange: (e) => setFilterToDate(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            })
          ]),

          // Created By
          React.createElement('div', { key: 'creator' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Người tạo'),
            React.createElement('select', {
              value: filterCreatedBy,
              onChange: (e) => setFilterCreatedBy(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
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
          ]),

          // Assigned To (Multi-select with checkboxes)
          React.createElement('div', { key: 'assigned' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, `Người nhận ${filterAssignedTo.length > 0 ? `(${filterAssignedTo.length})` : ''}`),
            React.createElement('div', {
              style: {
                maxHeight: '200px',
                overflow: 'auto',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                padding: '8px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            }, [
              React.createElement('input', {
                type: 'text',
                placeholder: 'Tìm kiếm người nhận...',
                value: filterAssignedToSearch,
                onChange: e => setFilterAssignedToSearch(e.target.value),
                style: { marginBottom: '8px', width: '100%', padding: '6px', fontSize: '14px', borderRadius: '4px', border: '1px solid #d1d5db' },
                key: 'searchbox'
              }),
              // "All" option
              React.createElement('div', {
                key: 'all',
                style: {
                  display: 'flex',
                  alignItems: 'center',
                  padding: '4px 0',
                  cursor: 'pointer',
                  marginBottom: '4px',
                  borderBottom: '1px solid #e5e7eb'
                },
                onClick: () => setFilterAssignedTo([])
              }, [
                React.createElement('input', {
                  type: 'checkbox',
                  checked: filterAssignedTo.length === 0,
                  onChange: () => { },
                  style: { marginRight: '8px', cursor: 'pointer' },
                  key: 'checkbox'
                }),
                React.createElement('span', { key: 'text' }, 'Tất cả')
              ]),
              // User options (filtered by search)
              ...allUsers
                .filter(user =>
                  user.name?.toLowerCase().includes(filterAssignedToSearch.toLowerCase()) ||
                  user.email?.toLowerCase().includes(filterAssignedToSearch.toLowerCase())
                )
                .map((user, idx) => {
                  const isSelected = filterAssignedTo.includes(user.email);
                  return React.createElement('div', {
                    key: idx,
                    style: {
                      display: 'flex',
                      alignItems: 'center',
                      padding: '4px 0',
                      cursor: 'pointer'
                    },
                    onClick: () => {
                      if (isSelected) {
                        setFilterAssignedTo(prev => prev.filter(e => e !== user.email));
                      } else {
                        setFilterAssignedTo(prev => [...prev, user.email]);
                      }
                    }
                  }, [
                    React.createElement('input', {
                      type: 'checkbox',
                      checked: isSelected,
                      onChange: () => { },
                      style: { marginRight: '8px', cursor: 'pointer' },
                      key: 'checkbox'
                    }),
                    React.createElement('span', { key: 'text' }, user.name || user.email.split('@')[0])
                  ]);
                })
            ])
          ]),

          // Priority
          React.createElement('div', { key: 'priority' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Ưu tiên'),
            React.createElement('select', {
              value: filterPriority,
              onChange: (e) => setFilterPriority(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            }, [
              React.createElement('option', { value: '', key: 'all' }, 'Tất cả'),
              React.createElement('option', { value: 'high', key: 'high' }, 'Cao'),
              React.createElement('option', { value: 'medium', key: 'med' }, 'Trung bình'),
              React.createElement('option', { value: 'low', key: 'low' }, 'Thấp')
            ])
          ]),

          // Status
          React.createElement('div', { key: 'status' }, [
            React.createElement('label', {
              style: { display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '5px', color: '#374151' },
              key: 'label'
            }, 'Trạng thái'),
            React.createElement('select', {
              value: filterStatus,
              onChange: (e) => setFilterStatus(e.target.value),
              style: {
                width: '100%',
                padding: '8px 10px',
                border: '1px solid #d1d5db',
                borderRadius: '6px',
                fontSize: '14px',
                boxSizing: 'border-box'
              },
              key: 'input'
            }, [
              React.createElement('option', { value: '', key: 'all' }, 'Tất cả'),
              React.createElement('option', { value: 'pending_acceptance', key: 'pending_accept' }, '⏳ Chờ xác nhận'),
              React.createElement('option', { value: 'in_progress', key: 'in_progress' }, '🔄 Đang thực hiện'),
              React.createElement('option', { value: 'not_completed', key: 'not_done' }, '📋 Chưa hoàn thành'),
              React.createElement('option', { value: 'completed', key: 'done' }, '✅ Hoàn thành')
            ])
          ])
        ]),

        // Reset Button
        React.createElement('button', {
          onClick: handleResetFilters,
          style: {
            padding: '8px 16px',
            background: '#6b7280',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            cursor: 'pointer',
            fontWeight: 600,
            fontSize: '13px'
          },
          key: 'reset'
        }, '🔄 Reset filter'),

        // Filter Info
        React.createElement('div', {
          style: {
            marginTop: '10px',
            padding: '8px 12px',
            background: '#f3f4f6',
            borderRadius: '6px',
            fontSize: '13px',
            color: '#374151'
          },
          key: 'info'
        }, `Đang hiển thị: ${filteredTasks.length} / ${tasks.length} task`)
      ])
    ]),

    // Stats Cards
    React.createElement('div', { className: 'tg-stats', key: 'stats' }, [
      React.createElement('div', {
        className: 'tg-stat-card',
        style: { background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)' },
        key: 'total'
      }, [
        React.createElement('div', { className: 'tg-stat-label', key: 'l' }, 'Tổng'),
        React.createElement('div', { className: 'tg-stat-value', key: 'v' }, stats.total || 0)
      ]),
      React.createElement('div', {
        className: 'tg-stat-card',
        style: { background: 'linear-gradient(135deg, #f59e0b 0%, #d97706 100%)' },
        key: 'pending_acceptance'
      }, [
        React.createElement('div', { className: 'tg-stat-label', key: 'l' }, 'Chờ xác nhận'),
        React.createElement('div', { className: 'tg-stat-value', key: 'v' }, stats.pending_acceptance || 0)
      ]),
      React.createElement('div', {
        className: 'tg-stat-card',
        style: { background: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)' },
        key: 'pending'
      }, [
        React.createElement('div', { className: 'tg-stat-label', key: 'l' }, 'Đang thực hiện'),
        React.createElement('div', { className: 'tg-stat-value', key: 'v' }, (stats.in_progress || 0) + (stats.pending || 0))
      ]),
      React.createElement('div', {
        className: 'tg-stat-card',
        style: { background: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)' },
        key: 'completed'
      }, [
        React.createElement('div', { className: 'tg-stat-label', key: 'l' }, 'Hoàn thành'),
        React.createElement('div', { className: 'tg-stat-value', key: 'v' }, stats.completed || 0)
      ]),
      React.createElement('div', {
        className: 'tg-stat-card',
        style: { background: 'linear-gradient(135deg, #fa709a 0%, #fee140 100%)' },
        key: 'high'
      }, [
        React.createElement('div', { className: 'tg-stat-label', key: 'l' }, 'Ưu tiên cao'),
        React.createElement('div', { className: 'tg-stat-value', key: 'v' }, stats.high_priority || 0)
      ])
    ]),

    // Table
    React.createElement('table', { className: 'tg-table', key: 'table' }, [
      React.createElement('thead', { key: 'thead' },
        React.createElement('tr', {}, [
          React.createElement('th', { key: 'id' }, 'ID'),
          React.createElement('th', { key: 'title' }, 'Tiêu đề'),
          React.createElement('th', { key: 'creator' }, '👤 Người tạo'),
          React.createElement('th', { key: 'due' }, 'Hạn'),
          React.createElement('th', { key: 'assign' }, '👥 Giao cho'),
          React.createElement('th', { key: 'recur' }, '🔁 Lặp lại'),
          React.createElement('th', { key: 'priority' }, 'Priority'),
          React.createElement('th', { key: 'tags' }, 'Tags'),
          React.createElement('th', { key: 'status' }, 'Trạng thái'),
          React.createElement('th', { key: 'actions' }, 'Thao tác')
        ])
      ),
      React.createElement('tbody', { key: 'tbody' },
        filteredTasks.map((task, idx) => {
          const priorityColor = priorityColors[task.priority] || priorityColors.medium;

          // Parse recurrence display
          let recurDisplay = '⚪ Một lần';
          if (task.recurrence_rule) {
            const rule = task.recurrence_rule.toLowerCase();
            let typeIcon = '🔁'; // Default: repeat

            // Check type
            if (rule.includes('type:remind')) {
              typeIcon = '🔔'; // remind
            }

            if (rule.includes('daily')) recurDisplay = `${typeIcon} Hàng ngày`;
            else if (rule.includes('weekly')) recurDisplay = `${typeIcon} Hàng tuần`;
            else if (rule.includes('monthly')) recurDisplay = `${typeIcon} Hàng tháng`;
            else if (rule.includes('yearly')) recurDisplay = `${typeIcon} Hàng năm`;
            else if (rule.includes('hourly')) recurDisplay = `${typeIcon} Theo giờ`;
            else if (rule.includes('minutely')) recurDisplay = `${typeIcon} Theo phút`;
          }

          return React.createElement('tr', { key: idx }, [
            React.createElement('td', { key: 'id' }, task.id),
            React.createElement('td', { key: 'title', style: { fontWeight: 500 } }, task.title),
            React.createElement('td', { key: 'creator', style: { fontSize: '12px' } },
              task.assigned_by_name || (task.assigned_by ? task.assigned_by.split('@')[0] : '-')
            ),
            React.createElement('td', { key: 'due' }, task.due_date || '-'),
            React.createElement('td', { key: 'assign', style: { fontSize: '12px' } },
              task.assigned_to
                ? task.assigned_to.split(',').map(email => {
                  const user = allUsers.find(u => u.email === email.trim());
                  const userName = user ? user.name : email.split('@')[0];
                  const ackStatus = (task.acknowledgments || []).find(a => a.user_email === email.trim());
                  const isAcknowledged = ackStatus && ackStatus.acknowledged;

                  return userName + (isAcknowledged ? ' ✅' : '');
                }).join(', ')
                : '-'
            ),
            React.createElement('td', { key: 'recur', style: { fontSize: '12px' } }, recurDisplay),
            React.createElement('td', { key: 'priority' },
              React.createElement('span', {
                className: 'tg-priority',
                style: { background: priorityColor }
              }, (task.priority || 'medium').toUpperCase())
            ),
            React.createElement('td', { key: 'tags' },
              (task.tags || []).map((tag, i) =>
                React.createElement('span', { className: 'tg-tag', key: i }, tag)
              )
            ),
            React.createElement('td', { key: 'status' },
              (() => {
                // Hiển thị status dựa trên task.status
                const status = task.status || (task.is_completed ? 'completed' : 'pending');

                if (status === 'completed' || task.is_completed) {
                  return React.createElement('span', {
                    className: 'tg-status-icon',
                    style: { color: '#10b981' }
                  }, '✅ Hoàn thành');
                } else if (status === 'pending_acceptance') {
                  return React.createElement('span', {
                    className: 'tg-status-icon',
                    style: { color: '#f59e0b', fontWeight: 600 }
                  }, '⏳ Chờ xác nhận');
                } else if (status === 'in_progress') {
                  return React.createElement('span', {
                    className: 'tg-status-icon',
                    style: { color: '#3b82f6' }
                  }, '🔄 Đang thực hiện');
                } else {
                  return React.createElement('span', {
                    className: 'tg-status-icon',
                    style: { color: '#6b7280' }
                  }, '📋 Chưa bắt đầu');
                }
              })()
            ),
            React.createElement('td', { key: 'actions' },
              React.createElement('div', { className: 'tg-actions' }, [
                React.createElement('button', {
                  className: 'tg-btn tg-btn-edit',
                  onClick: (e) => openEditModal(task, e),
                  key: 'edit'
                }, '✏️ Sửa'),
                !task.is_completed && (() => {
                  // Lấy thông tin user hiện tại từ props (người đang đăng nhập)
                  // KHÔNG dùng task.user_email vì đó là người tạo task
                  const currentUserEmail = data.currentUserEmail || 'default@local';
                  const taskStatus = task.status || (task.is_completed ? 'completed' : 'pending');
                  const ackStatus = (task.acknowledgments || []).find(a => a.user_email === currentUserEmail);
                  const isAcknowledged = ackStatus && ackStatus.acknowledged;
                  const isAssignedToMe = task.assigned_to && task.assigned_to.includes(currentUserEmail);

                  // LOGIC MỚI: Dựa trên task.status
                  // 1. Task status = 'pending_acceptance' VÀ user chưa acknowledge → Nút Xác nhận
                  // 2. Task status = 'in_progress' HOẶC (pending_acceptance nhưng user đã acknowledge) → Nút Hoàn thành
                  // 3. Task status = 'pending' (task tự tạo, không giao ai) → Nút Hoàn thành

                  if (taskStatus === 'pending_acceptance' && isAssignedToMe && !isAcknowledged) {
                    // HIỂN THỊ NÚT "XÁC NHẬN" (Accept)
                    return React.createElement('button', {
                      className: 'tg-btn tg-btn-acknowledge',
                      onClick: (e) => handleAcknowledge(task, e),
                      key: 'acknowledge',
                      style: {
                        background: 'linear-gradient(135deg, #f59e0b 0%, #d97706 100%)',
                        color: 'white',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                        fontWeight: 600,
                        boxShadow: '0 2px 8px rgba(245, 158, 11, 0.3)'
                      }
                    }, [React.createElement('span', { key: 'icon' }, '👍'), 'Xác nhận nhận việc']);
                  } else if (taskStatus === 'in_progress' || taskStatus === 'pending' || isAcknowledged) {
                    // HIỂN THỊ NÚT "HOÀN THÀNH" (Complete)
                    return React.createElement('button', {
                      className: 'tg-btn tg-btn-complete',
                      onClick: (e) => handleComplete(task, e),
                      key: 'complete',
                      style: {
                        background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
                        color: 'white',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                        boxShadow: '0 2px 8px rgba(16, 185, 129, 0.3)'
                      }
                    }, [React.createElement('span', { key: 'icon' }, '✓'), 'Hoàn thành']);
                  }
                  return null;
                })(),
                React.createElement('button', {
                  className: 'tg-btn tg-btn-delete',
                  onClick: (e) => handleDelete(task, e),
                  key: 'delete',
                  style: { background: '#ef4444', color: 'white', display: 'flex', alignItems: 'center', gap: '4px' }
                }, [React.createElement('span', { key: 'icon', style: { filter: 'brightness(0) invert(1)' } }, '🗑'), 'Xóa'])
              ])
            )
          ]);
        })
      )
    ]),

    // Edit Modal
    editModal && React.createElement('div', {
      className: 'tg-modal-overlay',
      onClick: () => setEditModal(null),
      key: 'modal'
    },
      React.createElement('div', {
        className: 'tg-modal',
        onClick: (e) => e.stopPropagation()
      }, [
        React.createElement('div', { className: 'tg-modal-title', key: 'title' },
          `✏️ Sửa công việc #${editModal.id}`
        ),
        React.createElement('div', { className: 'tg-modal-body', key: 'body' },
          React.createElement('form', { onSubmit: handleEditSubmit, id: 'edit-task-form', key: 'form' }, [
            // Row 1: Title + Due Date
            React.createElement('div', { className: 'tg-form-row', key: 'row1' }, [
              React.createElement('div', { className: 'tg-form-group', key: 'title' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '📝 Tiêu đề'),
                React.createElement('input', {
                  className: 'tg-form-input',
                  type: 'text',
                  value: editForm.title,
                  onChange: (e) => setEditForm({ ...editForm, title: e.target.value }),
                  key: 'i'
                })
              ]),
              React.createElement('div', { className: 'tg-form-group', key: 'due' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '⏰ Thời hạn (Ngày & Giờ)'),
                React.createElement('input', {
                  className: 'tg-form-input',
                  type: 'datetime-local',
                  value: editForm.due_date,
                  onChange: (e) => setEditForm({ ...editForm, due_date: e.target.value }),
                  key: 'i'
                })
              ])
            ]),

            // Row 2: Description (full width)
            React.createElement('div', { className: 'tg-form-group', key: 'desc' }, [
              React.createElement('label', { className: 'tg-form-label', key: 'l' }, '📄 Mô tả'),
              React.createElement('textarea', {
                className: 'tg-form-textarea',
                value: editForm.description,
                onChange: (e) => setEditForm({ ...editForm, description: e.target.value }),
                style: { minHeight: '60px' },
                key: 'i'
              })
            ]),

            // Row 3: Priority + Tags
            React.createElement('div', { className: 'tg-form-row', key: 'row3' }, [
              React.createElement('div', { className: 'tg-form-group', key: 'priority' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '🎯 Priority'),
                React.createElement('select', {
                  className: 'tg-form-select',
                  value: editForm.priority,
                  onChange: (e) => setEditForm({ ...editForm, priority: e.target.value }),
                  key: 'i'
                }, [
                  React.createElement('option', { value: 'low', key: 'low' }, 'LOW'),
                  React.createElement('option', { value: 'medium', key: 'med' }, 'MEDIUM'),
                  React.createElement('option', { value: 'high', key: 'high' }, 'HIGH')
                ])
              ]),
              React.createElement('div', { className: 'tg-form-group', key: 'tags' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '🏷️ Tags (cách nhau bởi dấu phẩy)'),
                React.createElement('input', {
                  className: 'tg-form-input',
                  type: 'text',
                  value: editForm.tags,
                  onChange: (e) => setEditForm({ ...editForm, tags: e.target.value }),
                  placeholder: 'work, urgent, meeting',
                  key: 'i'
                })
              ])
            ]),

            // Row 4: Assign Users (full width)
            React.createElement('div', { className: 'tg-form-group', key: 'assign' }, [
              React.createElement('label', { className: 'tg-form-label', key: 'l' }, '👥 Giao cho (Multi-select)'),
              React.createElement('div', {
                style: { fontSize: '11px', color: '#6b7280', marginBottom: '6px' },
                key: 'help'
              }, 'Tìm kiếm và chọn nhiều người cùng lúc'),

              // Search box
              React.createElement('div', { className: 'tg-user-select-container', key: 'container' }, [
                React.createElement('input', {
                  className: 'tg-user-search',
                  type: 'text',
                  placeholder: '🔍 Tìm kiếm theo tên hoặc email...',
                  value: userSearch,
                  onChange: (e) => setUserSearch(e.target.value),
                  key: 'search'
                }),

                // User list with checkboxes
                React.createElement('div', { className: 'tg-user-list', key: 'list' },
                  filteredUsers.map(user => {
                    const isSelected = (editForm.assigned_to || []).includes(user.email);
                    return React.createElement('div', {
                      className: 'tg-user-item',
                      key: user.email,
                      onClick: () => toggleUserSelection(user.email)
                    }, [
                      React.createElement('input', {
                        type: 'checkbox',
                        checked: isSelected,
                        onChange: () => { },
                        key: 'check'
                      }),
                      React.createElement('span', { key: 'name' }, `${user.name} (${user.email})`)
                    ]);
                  })
                )
              ]),

              // Selected users tags
              (editForm.assigned_to && editForm.assigned_to.length > 0) &&
              React.createElement('div', { className: 'tg-selected-users', key: 'selected' },
                editForm.assigned_to.map(email => {
                  const user = allUsers.find(u => u.email === email);
                  const ackStatus = (editForm.acknowledgments || []).find(a => a.user_email === email);
                  const isAcknowledged = ackStatus && ackStatus.acknowledged;

                  return React.createElement('span', {
                    className: 'tg-user-tag',
                    key: email,
                    style: isAcknowledged ? { backgroundColor: '#10b981' } : {}
                  }, [
                    React.createElement('span', { key: 'name' }, user ? user.name : email),
                    isAcknowledged && React.createElement('span', { key: 'check', style: { marginLeft: '4px' } }, '✅'),
                    React.createElement('span', {
                      className: 'tg-user-tag-remove',
                      onClick: (e) => {
                        e.stopPropagation();
                        removeUser(email);
                      },
                      key: 'remove'
                    }, '×')
                  ]);
                })
              )
            ]),

            // Row 5: Recurrence Type + Frequency
            React.createElement('div', { className: 'tg-form-row', key: 'row5' }, [
              // Only show Type if freq is NOT once
              editForm.recurrence_freq !== 'once' && React.createElement('div', { className: 'tg-form-group', key: 'recur-type' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '🔔 Loại lặp lại'),
                React.createElement('select', {
                  className: 'tg-form-select',
                  value: editForm.recurrence_type || 'repeat',
                  onChange: (e) => setEditForm({ ...editForm, recurrence_type: e.target.value }),
                  key: 'i'
                }, [
                  React.createElement('option', { value: 'repeat', key: '1' }, '🔁 Lặp lại (Tạo task mới)'),
                  React.createElement('option', { value: 'remind', key: '2' }, '🔔 Nhắc lại (Chỉ thông báo)')
                ])
              ]),
              React.createElement('div', { className: 'tg-form-group', key: 'recur' }, [
                React.createElement('label', { className: 'tg-form-label', key: 'l' }, '🔁 Tần suất lặp lại'),
                React.createElement('select', {
                  className: 'tg-form-select',
                  value: editForm.recurrence_freq,
                  onChange: (e) => setEditForm({ ...editForm, recurrence_freq: e.target.value }),
                  key: 'i'
                }, [
                  React.createElement('option', { value: 'once', key: '1' }, '⚪ Một lần'),
                  React.createElement('option', { value: 'minutely', key: '2' }, '⏱️ Theo phút'),
                  React.createElement('option', { value: 'hourly', key: '3' }, '🕐 Theo giờ'),
                  React.createElement('option', { value: 'daily', key: '4' }, '📅 Hàng ngày'),
                  React.createElement('option', { value: 'weekly', key: '5' }, '📆 Hàng tuần'),
                  React.createElement('option', { value: 'monthly', key: '6' }, '📊 Hàng tháng'),
                  React.createElement('option', { value: 'yearly', key: '7' }, '🗓️ Hàng năm')
                ])
              ])
            ]),

            // Interval (if not once)
            editForm.recurrence_freq !== 'once' && React.createElement('div', { className: 'tg-form-group', key: 'interval' }, [
              React.createElement('label', { className: 'tg-form-label', key: 'l' },
                `🔢 Lặp lại sau mỗi (${editForm.recurrence_freq === 'minutely' ? 'phút' : editForm.recurrence_freq === 'hourly' ? 'giờ' : editForm.recurrence_freq === 'daily' ? 'ngày' : editForm.recurrence_freq === 'weekly' ? 'tuần' : editForm.recurrence_freq === 'monthly' ? 'tháng' : 'năm'})`
              ),
              React.createElement('input', {
                className: 'tg-form-input',
                type: 'number',
                min: '1',
                value: editForm.recurrence_interval,
                onChange: (e) => setEditForm({ ...editForm, recurrence_interval: e.target.value }),
                placeholder: '1',
                key: 'i'
              })
            ]),

            // Weekly: Choose days
            editForm.recurrence_freq === 'weekly' && React.createElement('div', { className: 'tg-form-group', key: 'byday' }, [
              React.createElement('label', { className: 'tg-form-label', key: 'l' }, '📆 Chọn các ngày trong tuần'),
              React.createElement('div', { style: { display: 'flex', gap: '8px', flexWrap: 'wrap' }, key: 'd' },
                ['MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU'].map((day, idx) => {
                  const labels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
                  const isSelected = (editForm.recurrence_byday || []).includes(day);
                  return React.createElement('button', {
                    type: 'button',
                    key: day,
                    style: {
                      padding: '8px 12px',
                      border: isSelected ? '2px solid #3b82f6' : '1px solid #d1d5db',
                      background: isSelected ? '#dbeafe' : 'white',
                      borderRadius: '6px',
                      cursor: 'pointer',
                      fontWeight: isSelected ? '600' : '400'
                    },
                    onClick: () => {
                      const days = editForm.recurrence_byday || [];
                      const newDays = days.includes(day)
                        ? days.filter(d => d !== day)
                        : [...days, day];
                      setEditForm({ ...editForm, recurrence_byday: newDays });
                    }
                  }, labels[idx]);
                })
              )
            ]),

            // Count or Until
            editForm.recurrence_freq !== 'once' && React.createElement('div', { className: 'tg-form-group', key: 'limit' }, [
              React.createElement('label', { className: 'tg-form-label', key: 'l' }, '⏹️ Giới hạn lặp lại (tùy chọn)'),
              React.createElement('div', {
                style: { fontSize: '11px', color: '#6b7280', marginBottom: '6px' },
                key: 'help'
              }, 'Chọn 1 trong 2: Số lần thực hiện HOẶC Đến ngày kết thúc (để trống = lặp mãi mãi)'),
              React.createElement('div', { style: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }, key: 'd' }, [
                React.createElement('div', { key: 'count-wrap' }, [
                  React.createElement('label', {
                    style: { fontSize: '12px', fontWeight: '600', color: '#374151', marginBottom: '4px', display: 'block' },
                    key: 'cl'
                  }, '🔢 Số lần thực hiện'),
                  React.createElement('input', {
                    className: 'tg-form-input',
                    type: 'number',
                    min: '1',
                    placeholder: 'VD: 10 (lặp 10 lần)',
                    value: editForm.recurrence_count,
                    onChange: (e) => setEditForm({ ...editForm, recurrence_count: e.target.value, recurrence_until: '' }),
                    key: 'count'
                  })
                ]),
                React.createElement('div', { key: 'until-wrap' }, [
                  React.createElement('label', {
                    style: { fontSize: '12px', fontWeight: '600', color: '#374151', marginBottom: '4px', display: 'block' },
                    key: 'ul'
                  }, '📅 Đến ngày'),
                  React.createElement('input', {
                    className: 'tg-form-input',
                    type: 'date',
                    value: editForm.recurrence_until,
                    onChange: (e) => setEditForm({ ...editForm, recurrence_until: e.target.value, recurrence_count: '' }),
                    key: 'until'
                  })
                ])
              ])
            ]),

          ])
        ),
        React.createElement('div', { className: 'tg-modal-footer', key: 'footer' },
          React.createElement('div', { className: 'tg-form-actions', key: 'actions' }, [
            React.createElement('button', {
              type: 'button',
              className: 'tg-btn-cancel',
              onClick: () => setEditModal(null),
              key: 'cancel'
            }, '❌ Hủy'),
            React.createElement('button', {
              type: 'button',
              className: 'tg-btn-save',
              onClick: handleEditSubmit,
              key: 'save'
            }, '💾 Lưu')
          ])
        )
      ])
    )
  ]);
}
