"use client";

/**
 * Notes Page - Hexadash Gallery Style
 * Layout giống gallery với grid cards nhỏ
 */

import { useState, useEffect, useCallback } from "react";
import { useSession } from "next-auth/react";
import NoteCard from "@/components/notes/NoteCard";
import ImageUploader from "@/components/notes/ImageUploader";
import {
    listNotes,
    searchNotes,
    createNoteWithFiles,
    deleteNote,
    type Note,
} from "@/lib/notes-api";

export default function NotesPage() {
    const { data: session } = useSession();
    const [notes, setNotes] = useState<Note[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Form state
    const [showCreateForm, setShowCreateForm] = useState(false);
    const [newNoteContent, setNewNoteContent] = useState("");
    const [newNoteFiles, setNewNoteFiles] = useState<File[]>([]);
    const [isCreating, setIsCreating] = useState(false);

    // Search state
    const [searchQuery, setSearchQuery] = useState("");
    const [isSearching, setIsSearching] = useState(false);
    const [searchResults, setSearchResults] = useState<Note[] | null>(null);

    // Filter state
    const [activeFilter, setActiveFilter] = useState("all");

    const userEmail = session?.user?.email || "";

    // Load notes
    const loadNotes = useCallback(async () => {
        if (!userEmail) return;

        setIsLoading(true);
        setError(null);
        try {
            const response = await listNotes(userEmail, { limit: 50 });
            if (response.success) {
                setNotes(response.notes);
            } else {
                setError(response.message);
            }
        } catch (e) {
            setError("Không thể tải danh sách ghi chú");
            console.error(e);
        } finally {
            setIsLoading(false);
        }
    }, [userEmail]);

    useEffect(() => {
        loadNotes();
    }, [loadNotes]);

    // Search notes
    const handleSearch = async () => {
        if (!searchQuery.trim() || !userEmail) return;

        setIsSearching(true);
        try {
            const response = await searchNotes(searchQuery, userEmail);
            if (response.success) {
                setSearchResults(response.results);
            } else {
                setError(response.message);
            }
        } catch (e) {
            setError("Lỗi tìm kiếm");
            console.error(e);
        } finally {
            setIsSearching(false);
        }
    };

    const clearSearch = () => {
        setSearchQuery("");
        setSearchResults(null);
    };

    // Create note
    const handleCreateNote = async () => {
        if (!newNoteContent.trim() || !userEmail) return;

        setIsCreating(true);
        try {
            const response = await createNoteWithFiles(
                newNoteContent,
                userEmail,
                newNoteFiles
            );

            if (response.success) {
                setNewNoteContent("");
                setNewNoteFiles([]);
                setShowCreateForm(false);
                await loadNotes();
            } else {
                setError(response.message);
            }
        } catch (e) {
            setError("Không thể tạo ghi chú");
            console.error(e);
        } finally {
            setIsCreating(false);
        }
    };

    // Delete note
    const handleDeleteNote = async (noteId: string) => {
        if (!userEmail) return;

        try {
            const response = await deleteNote(noteId, userEmail);
            if (response.success) {
                setNotes((prev) => prev.filter((n) => n.id !== noteId));
                if (searchResults) {
                    setSearchResults((prev) =>
                        prev ? prev.filter((n) => n.id !== noteId) : null
                    );
                }
            } else {
                setError(response.message);
            }
        } catch (e) {
            setError("Không thể xóa ghi chú");
            console.error(e);
        }
    };

    // Get unique categories for filter
    const categories = ["all", ...new Set(notes.map(n => n.fact_label || "General"))];

    // Filter notes
    const displayedNotes = searchResults !== null
        ? searchResults
        : activeFilter === "all"
            ? notes
            : notes.filter(n => n.fact_label === activeFilter);

    return (
        <div className="min-h-screen" style={{ background: '#F8F9FB' }}>
            {/* Header - Hexadash Style */}
            <header className="sticky top-0 z-40" style={{
                background: '#fff',
                borderBottom: '1px solid #F1F2F6'
            }}>
                <div className="max-w-7xl mx-auto px-6 py-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                            <div
                                className="w-10 h-10 rounded-lg flex items-center justify-center"
                                style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                            >
                                <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                </svg>
                            </div>
                            <div>
                                <h4 className="text-lg font-semibold" style={{ color: '#0A0A0A' }}>Gallery</h4>
                            </div>
                        </div>

                        {/* Breadcrumb */}
                        <nav className="flex items-center gap-2 text-sm">
                            <a href="/" style={{ color: '#8231D3' }}>🏠 Home</a>
                            <span style={{ color: '#747474' }}>/</span>
                            <span style={{ color: '#666D92' }}>Notes</span>
                        </nav>
                    </div>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-6 py-6">
                {/* Search + Create Row */}
                <div className="flex flex-wrap gap-4 mb-6">
                    {/* Search */}
                    <div className="flex-1 min-w-[200px] relative">
                        <svg className="w-5 h-5 absolute left-4 top-1/2 -translate-y-1/2" style={{ color: '#747474' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                        </svg>
                        <input
                            type="text"
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                            placeholder="Tìm kiếm..."
                            className="w-full h-10 pl-12 pr-4 rounded-lg border-0"
                            style={{ background: '#fff', color: '#404040' }}
                        />
                    </div>

                    {searchQuery && (
                        <button onClick={clearSearch} className="h-10 px-4 rounded-lg" style={{ background: '#fff', color: '#404040' }}>
                            Xóa
                        </button>
                    )}

                    <button
                        onClick={() => setShowCreateForm(true)}
                        className="h-10 px-5 rounded-lg flex items-center gap-2 text-white font-medium"
                        style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                    >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                        </svg>
                        Thêm ghi chú
                    </button>
                </div>

                {/* Filter Tabs - Hexadash Style */}
                <div className="mb-6 px-6 py-3 rounded-xl" style={{ background: '#fff' }}>
                    <ul className="flex flex-wrap gap-2">
                        {categories.map((cat) => (
                            <li
                                key={cat}
                                onClick={() => setActiveFilter(cat)}
                                className={`px-4 py-2 rounded-md cursor-pointer text-sm font-medium transition-all ${activeFilter === cat
                                        ? 'text-white'
                                        : ''
                                    }`}
                                style={{
                                    background: activeFilter === cat ? '#8231D3' : 'transparent',
                                    color: activeFilter === cat ? '#fff' : '#404040'
                                }}
                            >
                                {cat === "all" ? "Tất cả" : cat}
                            </li>
                        ))}
                    </ul>
                </div>

                {/* Create Modal */}
                {showCreateForm && (
                    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(0,0,0,0.5)' }}>
                        <div className="w-full max-w-lg rounded-xl overflow-hidden" style={{ background: '#fff' }}>
                            <div className="px-6 py-4 flex items-center justify-between" style={{ borderBottom: '1px solid #F1F2F6' }}>
                                <h5 className="font-semibold" style={{ color: '#0A0A0A' }}>Ghi chú mới</h5>
                                <button onClick={() => { setShowCreateForm(false); setNewNoteContent(""); setNewNoteFiles([]); }} style={{ color: '#747474' }}>
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                    </svg>
                                </button>
                            </div>
                            <div className="p-6">
                                <textarea
                                    value={newNoteContent}
                                    onChange={(e) => setNewNoteContent(e.target.value)}
                                    placeholder="Nhập nội dung..."
                                    rows={4}
                                    className="w-full p-4 rounded-lg border resize-none"
                                    style={{ borderColor: '#E3E6EF', color: '#404040' }}
                                />
                                <div className="mt-4">
                                    <ImageUploader onFilesSelected={setNewNoteFiles} maxFiles={5} maxSizeMB={10} />
                                </div>
                                <div className="mt-6 flex justify-end gap-3">
                                    <button onClick={() => { setShowCreateForm(false); setNewNoteContent(""); setNewNoteFiles([]); }} className="px-5 py-2 rounded-md" style={{ color: '#404040' }}>
                                        Hủy
                                    </button>
                                    <button
                                        onClick={handleCreateNote}
                                        disabled={!newNoteContent.trim() || isCreating}
                                        className="px-5 py-2 rounded-md text-white font-medium disabled:opacity-50"
                                        style={{ background: '#8231D3' }}
                                    >
                                        {isCreating ? "Đang lưu..." : "Lưu"}
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {/* Error */}
                {error && (
                    <div className="mb-6 px-5 py-4 rounded-lg flex items-center gap-3" style={{ background: 'rgba(255,77,79,0.08)', borderLeft: '4px solid #ff4d4f' }}>
                        <span style={{ color: '#ff4d4f' }}>{error}</span>
                        <button onClick={() => setError(null)} className="ml-auto" style={{ color: '#ff4d4f' }}>✕</button>
                    </div>
                )}

                {/* Loading Skeleton - Gallery Grid */}
                {isLoading && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                        {[1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
                            <div key={i} className="rounded-xl overflow-hidden" style={{ background: '#fff' }}>
                                <div className="aspect-[4/3] skeleton"></div>
                                <div className="px-6 py-5">
                                    <div className="skeleton h-4 w-3/4 mb-2"></div>
                                    <div className="skeleton h-3 w-1/2"></div>
                                </div>
                            </div>
                        ))}
                    </div>
                )}

                {/* Empty State */}
                {!isLoading && displayedNotes.length === 0 && (
                    <div className="text-center py-16 rounded-xl" style={{ background: '#fff' }}>
                        <div className="inline-flex items-center justify-center w-20 h-20 rounded-full mb-6" style={{ background: 'rgba(130,49,211,0.08)' }}>
                            <svg className="w-10 h-10" style={{ color: '#8231D3' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                            </svg>
                        </div>
                        <h5 className="text-lg font-semibold mb-2" style={{ color: '#0A0A0A' }}>
                            {searchResults !== null ? "Không tìm thấy" : "Chưa có ghi chú"}
                        </h5>
                        <p style={{ color: '#747474' }}>
                            {searchResults !== null ? "Thử từ khóa khác" : "Tạo ghi chú đầu tiên"}
                        </p>
                    </div>
                )}

                {/* Notes Grid - Hexadash Gallery Style */}
                {!isLoading && displayedNotes.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                        {displayedNotes.map((note, index) => (
                            <div
                                key={note.id}
                                className="rounded-xl overflow-hidden animate-fade-in"
                                style={{
                                    background: '#fff',
                                    animationDelay: `${index * 50}ms`
                                }}
                            >
                                {/* Image Section */}
                                {note.attachments && note.attachments.length > 0 && note.attachments[0].type === 'image' ? (
                                    <div className="aspect-[4/3] overflow-hidden cursor-pointer relative group">
                                        <img
                                            src={`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:9001'}${note.attachments[0].thumbnail_url || note.attachments[0].url}`}
                                            alt={note.content.slice(0, 50)}
                                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                                        />
                                        {note.attachment_count > 1 && (
                                            <div className="absolute bottom-2 right-2 px-2 py-1 rounded text-xs text-white" style={{ background: 'rgba(0,0,0,0.6)' }}>
                                                +{note.attachment_count - 1}
                                            </div>
                                        )}
                                    </div>
                                ) : (
                                    <div className="aspect-[4/3] flex items-center justify-center" style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}>
                                        <svg className="w-12 h-12 text-white opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                        </svg>
                                    </div>
                                )}

                                {/* Content Section */}
                                <div className="px-6 py-5">
                                    <p className="font-medium mb-1 line-clamp-2" style={{ color: '#0A0A0A' }}>
                                        {note.content.slice(0, 60)}{note.content.length > 60 ? '...' : ''}
                                    </p>
                                    <div className="flex items-center justify-between">
                                        <span className="text-xs" style={{ color: '#747474' }}>{note.fact_label}</span>
                                        <button
                                            onClick={() => handleDeleteNote(note.id)}
                                            className="text-xs hover:opacity-70"
                                            style={{ color: '#ff4d4f' }}
                                        >
                                            Xóa
                                        </button>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </main>
        </div>
    );
}
