"use client";

/**
 * NoteCard.tsx - Hexadash Theme
 * Component hiển thị một ghi chú với thumbnails
 */

import { useState } from "react";
import type { Note, Attachment } from "@/lib/notes-api";
import { getFileUrl, formatTimestamp, formatFileSize } from "@/lib/notes-api";
import ImageLightbox from "./ImageLightbox";

interface NoteCardProps {
    note: Note;
    onDelete?: (noteId: string) => void;
    onEdit?: (note: Note) => void;
    className?: string;
}

export default function NoteCard({
    note,
    onDelete,
    onEdit,
    className = "",
}: NoteCardProps) {
    const [showLightbox, setShowLightbox] = useState(false);
    const [lightboxIndex, setLightboxIndex] = useState(0);
    const [showMenu, setShowMenu] = useState(false);
    const [isDeleting, setIsDeleting] = useState(false);

    const imageAttachments = note.attachments.filter((a) => a.type === "image");
    const docAttachments = note.attachments.filter((a) => a.type === "document");

    const handleThumbnailClick = (index: number) => {
        setLightboxIndex(index);
        setShowLightbox(true);
    };

    const handleDelete = async () => {
        if (!onDelete || isDeleting) return;

        if (!confirm("Bạn có chắc muốn xóa ghi chú này?")) {
            return;
        }

        setIsDeleting(true);
        try {
            await onDelete(note.id);
        } finally {
            setIsDeleting(false);
            setShowMenu(false);
        }
    };

    return (
        <>
            <div className={`hexadash-card note-card ${className}`}>
                {/* Header */}
                <div
                    className="flex items-center justify-between px-5 py-4"
                    style={{ borderBottom: '1px solid var(--border-regular)' }}
                >
                    <div className="flex items-center gap-3">
                        <span
                            className={`hexadash-badge ${note.fact_key === "general"
                                    ? ""
                                    : "hexadash-badge-primary"
                                }`}
                            style={note.fact_key === "general" ? {
                                background: 'var(--border-regular)',
                                color: 'var(--body)'
                            } : {}}
                        >
                            {note.fact_label}
                        </span>
                        <span style={{ color: 'var(--light)', fontSize: '13px' }}>
                            {formatTimestamp(note.timestamp)}
                        </span>
                    </div>

                    {/* Menu */}
                    <div className="relative">
                        <button
                            onClick={() => setShowMenu(!showMenu)}
                            className="p-2 rounded-lg transition-colors hover:opacity-70"
                            style={{ color: 'var(--light)' }}
                        >
                            <svg
                                className="w-5 h-5"
                                fill="currentColor"
                                viewBox="0 0 20 20"
                            >
                                <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                            </svg>
                        </button>

                        {showMenu && (
                            <div
                                className="absolute right-0 mt-2 w-40 rounded-lg shadow-xl z-10"
                                style={{
                                    background: 'var(--card-bg)',
                                    border: '1px solid var(--border-regular)',
                                    boxShadow: '0 15px 50px rgba(146, 153, 184, 0.2)'
                                }}
                            >
                                {onEdit && (
                                    <button
                                        onClick={() => {
                                            onEdit(note);
                                            setShowMenu(false);
                                        }}
                                        className="w-full px-4 py-3 text-left text-sm flex items-center gap-3 hover:opacity-70"
                                        style={{ color: 'var(--body)' }}
                                    >
                                        <svg
                                            className="w-4 h-4"
                                            fill="none"
                                            stroke="currentColor"
                                            viewBox="0 0 24 24"
                                        >
                                            <path
                                                strokeLinecap="round"
                                                strokeLinejoin="round"
                                                strokeWidth={2}
                                                d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
                                            />
                                        </svg>
                                        Chỉnh sửa
                                    </button>
                                )}
                                {onDelete && (
                                    <button
                                        onClick={handleDelete}
                                        disabled={isDeleting}
                                        className="w-full px-4 py-3 text-left text-sm flex items-center gap-3 disabled:opacity-50"
                                        style={{ color: 'var(--danger)' }}
                                    >
                                        <svg
                                            className="w-4 h-4"
                                            fill="none"
                                            stroke="currentColor"
                                            viewBox="0 0 24 24"
                                        >
                                            <path
                                                strokeLinecap="round"
                                                strokeLinejoin="round"
                                                strokeWidth={2}
                                                d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                                            />
                                        </svg>
                                        {isDeleting ? "Đang xóa..." : "Xóa"}
                                    </button>
                                )}
                            </div>
                        )}
                    </div>
                </div>

                {/* Content */}
                <div className="p-5">
                    <p
                        className="whitespace-pre-wrap break-words leading-relaxed"
                        style={{ color: 'var(--body)' }}
                    >
                        {note.content}
                    </p>
                </div>

                {/* Image Thumbnails */}
                {imageAttachments.length > 0 && (
                    <div className="px-5 pb-5">
                        <div
                            className={`note-images-grid ${imageAttachments.length === 1 ? "cols-1" : ""
                                } ${imageAttachments.length === 2 ? "cols-2" : ""} ${imageAttachments.length >= 3 ? "cols-3" : ""
                                }`}
                        >
                            {imageAttachments.slice(0, 4).map((att, index) => (
                                <div
                                    key={index}
                                    onClick={() => handleThumbnailClick(index)}
                                    className="note-thumbnail"
                                >
                                    <img
                                        src={getFileUrl(att.thumbnail_url || att.url)}
                                        alt={att.original_name}
                                    />
                                    {/* Overlay for 4th+ images */}
                                    {index === 3 && imageAttachments.length > 4 && (
                                        <div
                                            className="absolute inset-0 flex items-center justify-center"
                                            style={{ background: 'rgba(0,0,0,0.6)' }}
                                        >
                                            <span className="text-white text-xl font-semibold">
                                                +{imageAttachments.length - 4}
                                            </span>
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Document Attachments */}
                {docAttachments.length > 0 && (
                    <div className="px-5 pb-5">
                        <div className="space-y-2">
                            {docAttachments.map((att, index) => (
                                <a
                                    key={index}
                                    href={getFileUrl(att.url)}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="flex items-center gap-4 p-3 rounded-lg transition-colors"
                                    style={{
                                        background: 'var(--primary-transparent)',
                                        color: 'var(--body)'
                                    }}
                                >
                                    <div
                                        className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0"
                                        style={{ background: 'var(--primary-transparent)' }}
                                    >
                                        <svg
                                            className="w-5 h-5"
                                            style={{ color: 'var(--primary)' }}
                                            fill="none"
                                            stroke="currentColor"
                                            viewBox="0 0 24 24"
                                        >
                                            <path
                                                strokeLinecap="round"
                                                strokeLinejoin="round"
                                                strokeWidth={2}
                                                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                                            />
                                        </svg>
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <p className="text-sm font-medium truncate">
                                            {att.original_name}
                                        </p>
                                        <p className="text-xs" style={{ color: 'var(--light)' }}>
                                            {formatFileSize(att.size_bytes)}
                                        </p>
                                    </div>
                                    <svg
                                        className="w-5 h-5 flex-shrink-0"
                                        style={{ color: 'var(--light)' }}
                                        fill="none"
                                        stroke="currentColor"
                                        viewBox="0 0 24 24"
                                    >
                                        <path
                                            strokeLinecap="round"
                                            strokeLinejoin="round"
                                            strokeWidth={2}
                                            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
                                        />
                                    </svg>
                                </a>
                            ))}
                        </div>
                    </div>
                )}
            </div>

            {/* Lightbox */}
            {showLightbox && imageAttachments.length > 0 && (
                <ImageLightbox
                    images={imageAttachments}
                    initialIndex={lightboxIndex}
                    onClose={() => setShowLightbox(false)}
                />
            )}
        </>
    );
}
