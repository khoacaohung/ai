/**
 * notes-api.ts
 * API client cho Notes với Attachments
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:9001';

// =========================================================
// TYPES
// =========================================================

export interface Attachment {
    type: 'image' | 'document';
    filename: string;
    original_name: string;
    mime_type: string;
    size_bytes: number;
    url: string;
    thumbnail_url?: string;
    width?: number;
    height?: number;
}

export interface Note {
    id: string;
    content: string;
    fact_key: string;
    fact_label: string;
    timestamp: string;
    user_id: string;
    attachments: Attachment[];
    has_attachments: boolean;
    attachment_count: number;
}

export interface NoteCreateResponse {
    success: boolean;
    note_id?: string;
    fact_key: string;
    fact_label: string;
    attachments: Attachment[];
    message: string;
}

export interface NoteListResponse {
    success: boolean;
    notes: Note[];
    total: number;
    has_more: boolean;
    message: string;
}

export interface NoteSearchResponse {
    success: boolean;
    results: Note[];
    query: string;
    total_found: number;
    message: string;
}

export interface NoteDeleteResponse {
    success: boolean;
    message: string;
    files_deleted: number;
}

// =========================================================
// API FUNCTIONS
// =========================================================

/**
 * Tạo ghi chú mới với files đính kèm
 */
export async function createNoteWithFiles(
    content: string,
    userEmail: string,
    files: File[] = [],
    options: {
        autoClassify?: boolean;
        isShared?: boolean;
    } = {}
): Promise<NoteCreateResponse> {
    const formData = new FormData();
    formData.append('content', content);
    formData.append('user_email', userEmail);
    formData.append('auto_classify', String(options.autoClassify ?? true));
    formData.append('is_shared', String(options.isShared ?? false));

    // Thêm files
    for (const file of files) {
        formData.append('files', file);
    }

    const response = await fetch(`${API_URL}/api/notes/create-with-files`, {
        method: 'POST',
        body: formData,
    });

    if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
    }

    return response.json();
}

/**
 * Tạo ghi chú chỉ với text (không có file)
 */
export async function createNote(
    content: string,
    userEmail: string,
    options: {
        autoClassify?: boolean;
        isShared?: boolean;
    } = {}
): Promise<NoteCreateResponse> {
    return createNoteWithFiles(content, userEmail, [], options);
}

/**
 * Lấy danh sách ghi chú
 */
export async function listNotes(
    userEmail: string,
    options: {
        limit?: number;
        offset?: number;
        includeAttachments?: boolean;
    } = {}
): Promise<NoteListResponse> {
    const params = new URLSearchParams({
        user_email: userEmail,
        limit: String(options.limit ?? 50),
        offset: String(options.offset ?? 0),
        include_attachments: String(options.includeAttachments ?? true),
    });

    const response = await fetch(`${API_URL}/api/notes/list?${params}`, {
        method: 'GET',
    });

    if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
    }

    return response.json();
}

/**
 * Tìm kiếm ghi chú theo nội dung
 */
export async function searchNotes(
    query: string,
    userEmail: string,
    options: {
        maxResults?: number;
        includeAttachments?: boolean;
    } = {}
): Promise<NoteSearchResponse> {
    const response = await fetch(`${API_URL}/api/notes/search`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            query,
            user_email: userEmail,
            max_results: options.maxResults ?? 20,
            include_attachments: options.includeAttachments ?? true,
        }),
    });

    if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
    }

    return response.json();
}

/**
 * Xóa ghi chú theo ID
 */
export async function deleteNote(
    noteId: string,
    userEmail: string
): Promise<NoteDeleteResponse> {
    const response = await fetch(`${API_URL}/api/notes/${noteId}`, {
        method: 'DELETE',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            user_email: userEmail,
        }),
    });

    if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
    }

    return response.json();
}

/**
 * Lấy URL đầy đủ cho file
 */
export function getFileUrl(relativePath: string): string {
    if (relativePath.startsWith('http')) {
        return relativePath;
    }
    return `${API_URL}${relativePath}`;
}

/**
 * Format timestamp thành chuỗi dễ đọc
 */
export function formatTimestamp(isoString: string): string {
    try {
        const date = new Date(isoString);
        const now = new Date();
        const diffMs = now.getTime() - date.getTime();
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMs / 3600000);
        const diffDays = Math.floor(diffMs / 86400000);

        if (diffMins < 1) return 'Vừa xong';
        if (diffMins < 60) return `${diffMins} phút trước`;
        if (diffHours < 24) return `${diffHours} giờ trước`;
        if (diffDays < 7) return `${diffDays} ngày trước`;

        return date.toLocaleDateString('vi-VN', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
        });
    } catch {
        return isoString;
    }
}

/**
 * Format file size thành chuỗi dễ đọc
 */
export function formatFileSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
