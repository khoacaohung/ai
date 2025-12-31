"use client";

/**
 * SaveNoteModal - Modal lưu message thành Note
 * Pre-fill content từ message, cho phép edit và lưu
 */

import { useState, useEffect } from "react";
import { createNoteWithFiles } from "@/lib/notes-api";

interface MessageToSave {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
    attachments?: {
        url: string;
        type: 'image' | 'document';
        filename: string;
    }[];
}

interface SaveNoteModalProps {
    isOpen: boolean;
    onClose: () => void;
    message: MessageToSave | null;
    userEmail: string;
    onSuccess: () => void;
}

export default function SaveNoteModal({
    isOpen,
    onClose,
    message,
    userEmail,
    onSuccess
}: SaveNoteModalProps) {
    const [content, setContent] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState("");

    // Pre-fill content when message changes
    useEffect(() => {
        if (message) {
            setContent(message.content);
            setError("");
        }
    }, [message]);

    const handleSave = async () => {
        if (!content.trim()) {
            setError("Nội dung không được để trống");
            return;
        }

        setIsLoading(true);
        setError("");

        try {
            const result = await createNoteWithFiles(content, userEmail);

            if (result.success) {
                onSuccess();
                onClose();
                setContent("");
            } else {
                setError(result.message || "Lỗi khi lưu ghi chú");
            }
        } catch (err) {
            console.error("Save note error:", err);
            setError("Đã xảy ra lỗi khi lưu ghi chú");
        } finally {
            setIsLoading(false);
        }
    };

    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
            {/* Backdrop */}
            <div
                className="absolute inset-0 bg-black/50"
                onClick={onClose}
            />

            {/* Modal */}
            <div
                className="relative w-full max-w-lg mx-4 rounded-xl shadow-xl"
                style={{ background: '#fff' }}
            >
                {/* Header */}
                <div
                    className="flex items-center justify-between px-6 py-4"
                    style={{ borderBottom: '1px solid #F1F2F6' }}
                >
                    <h3 className="font-semibold text-lg" style={{ color: '#0A0A0A' }}>
                        📝 Lưu thành Ghi chú
                    </h3>
                    <button
                        onClick={onClose}
                        className="w-8 h-8 rounded-full flex items-center justify-center"
                        style={{ background: '#F8F9FB', color: '#747474' }}
                    >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                {/* Body */}
                <div className="p-6">
                    {message && (
                        <div className="mb-4 text-sm" style={{ color: '#747474' }}>
                            <span>Từ tin nhắn của </span>
                            <span
                                className="px-2 py-0.5 rounded-full text-xs"
                                style={{
                                    background: message.role === 'user'
                                        ? 'rgba(130,49,211,0.1)'
                                        : 'rgba(88,64,255,0.1)',
                                    color: message.role === 'user' ? '#8231D3' : '#5840FF'
                                }}
                            >
                                {message.role === 'user' ? 'Bạn' : 'AI Assistant'}
                            </span>
                        </div>
                    )}

                    <textarea
                        value={content}
                        onChange={(e) => setContent(e.target.value)}
                        placeholder="Nhập nội dung ghi chú..."
                        rows={6}
                        className="w-full px-4 py-3 rounded-lg resize-none focus:outline-none focus:ring-2"
                        style={{
                            background: '#F8F9FB',
                            border: '1px solid #E3E6EF',
                            color: '#404040',
                        }}
                    />

                    {error && (
                        <div
                            className="mt-3 px-3 py-2 rounded-lg text-sm"
                            style={{ background: 'rgba(255,77,79,0.1)', color: '#ff4d4f' }}
                        >
                            {error}
                        </div>
                    )}
                </div>

                {/* Footer */}
                <div
                    className="flex justify-end gap-3 px-6 py-4"
                    style={{ borderTop: '1px solid #F1F2F6' }}
                >
                    <button
                        onClick={onClose}
                        className="px-5 py-2.5 rounded-lg font-medium"
                        style={{ background: '#F8F9FB', color: '#747474' }}
                    >
                        Hủy
                    </button>
                    <button
                        onClick={handleSave}
                        disabled={isLoading || !content.trim()}
                        className="px-5 py-2.5 rounded-lg font-medium text-white disabled:opacity-50"
                        style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                    >
                        {isLoading ? (
                            <span className="flex items-center gap-2">
                                <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                                </svg>
                                Đang lưu...
                            </span>
                        ) : (
                            "Lưu ghi chú"
                        )}
                    </button>
                </div>
            </div>
        </div>
    );
}
