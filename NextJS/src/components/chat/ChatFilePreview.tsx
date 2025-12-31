"use client";

/**
 * ChatFilePreview - Preview files đã chọn trước khi gửi
 * Hiển thị grid thumbnails với nút xóa
 */

import { formatFileSize } from "@/lib/notes-api";

interface ChatFilePreviewProps {
    files: File[];
    previewUrls: string[];
    onRemove: (index: number) => void;
}

export default function ChatFilePreview({ files, previewUrls, onRemove }: ChatFilePreviewProps) {
    if (files.length === 0) return null;

    return (
        <div className="px-6 py-3" style={{ background: '#fff', borderTop: '1px solid #F1F2F6' }}>
            <div className="max-w-4xl mx-auto">
                <div className="flex items-center gap-2 mb-2">
                    <span className="text-sm font-medium" style={{ color: '#0A0A0A' }}>
                        📎 Đính kèm ({files.length})
                    </span>
                </div>
                <div className="flex flex-wrap gap-3">
                    {files.map((file, index) => {
                        const isImage = file.type.startsWith('image/');
                        return (
                            <div
                                key={index}
                                className="relative group"
                                style={{
                                    width: '80px',
                                    height: '80px',
                                }}
                            >
                                {isImage && previewUrls[index] ? (
                                    <img
                                        src={previewUrls[index]}
                                        alt={file.name}
                                        className="w-full h-full object-cover rounded-lg"
                                        style={{ border: '1px solid #E3E6EF' }}
                                    />
                                ) : (
                                    <div
                                        className="w-full h-full flex flex-col items-center justify-center rounded-lg"
                                        style={{ background: '#F8F9FB', border: '1px solid #E3E6EF' }}
                                    >
                                        <svg className="w-6 h-6 mb-1" style={{ color: '#747474' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                        </svg>
                                        <span className="text-xs truncate max-w-full px-1" style={{ color: '#747474' }}>
                                            {file.name.split('.').pop()?.toUpperCase()}
                                        </span>
                                    </div>
                                )}

                                {/* Remove button */}
                                <button
                                    type="button"
                                    onClick={() => onRemove(index)}
                                    className="absolute -top-2 -right-2 w-5 h-5 rounded-full flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                                    style={{ background: '#ff4d4f', color: '#fff' }}
                                >
                                    <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                    </svg>
                                </button>

                                {/* File size indicator */}
                                <div
                                    className="absolute bottom-0 left-0 right-0 text-center py-0.5 rounded-b-lg"
                                    style={{ background: 'rgba(0,0,0,0.6)', color: '#fff', fontSize: '10px' }}
                                >
                                    {formatFileSize(file.size)}
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}
