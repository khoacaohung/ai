"use client";

/**
 * Chat Page - Hexadash Style với Notes Integration
 * Features:
 * - Chat với AI Assistant (streaming)
 * - Upload ảnh/files
 * - Lưu message thành Note
 * - Hiển thị images inline
 */

import { useState, useRef, useEffect, FormEvent, ChangeEvent } from "react";
import { useSession } from "next-auth/react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ChatFilePreview, SaveNoteModal, ChatImageDisplay } from "@/components/chat";
import { createNoteWithFiles } from "@/lib/notes-api";

interface MessageAttachment {
    url: string;
    type: 'image' | 'document';
    filename: string;
}

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
    attachments?: MessageAttachment[];
}

export default function ChatPage() {
    const { data: session } = useSession();
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [streamingContent, setStreamingContent] = useState("");
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    // File upload states
    const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
    const [previewUrls, setPreviewUrls] = useState<string[]>([]);

    // Save Note Modal states
    const [showSaveNoteModal, setShowSaveNoteModal] = useState(false);
    const [messageToSave, setMessageToSave] = useState<Message | null>(null);

    // Success toast
    const [showToast, setShowToast] = useState(false);
    const [toastMessage, setToastMessage] = useState("");

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages, streamingContent]);

    // Cleanup preview URLs on unmount
    useEffect(() => {
        return () => {
            previewUrls.forEach(url => URL.revokeObjectURL(url));
        };
    }, [previewUrls]);

    // Handle file selection
    const handleFileSelect = (e: ChangeEvent<HTMLInputElement>) => {
        const files = e.target.files;
        if (!files) return;

        const newFiles: File[] = [];
        const newUrls: string[] = [];

        Array.from(files).forEach(file => {
            // Validate file size (max 10MB)
            if (file.size > 10 * 1024 * 1024) {
                showToastMessage(`File "${file.name}" quá lớn (max 10MB)`);
                return;
            }

            newFiles.push(file);

            // Create preview URL for images
            if (file.type.startsWith('image/')) {
                newUrls.push(URL.createObjectURL(file));
            } else {
                newUrls.push('');
            }
        });

        setSelectedFiles(prev => [...prev, ...newFiles]);
        setPreviewUrls(prev => [...prev, ...newUrls]);

        // Reset input
        e.target.value = '';
    };

    // Remove file from selection
    const removeFile = (index: number) => {
        setSelectedFiles(prev => prev.filter((_, i) => i !== index));
        setPreviewUrls(prev => {
            const newUrls = prev.filter((_, i) => i !== index);
            // Revoke removed URL
            if (prev[index]) URL.revokeObjectURL(prev[index]);
            return newUrls;
        });
    };

    // Show toast message
    const showToastMessage = (msg: string) => {
        setToastMessage(msg);
        setShowToast(true);
        setTimeout(() => setShowToast(false), 3000);
    };

    // Handle save as note
    const handleSaveAsNote = (message: Message) => {
        setMessageToSave(message);
        setShowSaveNoteModal(true);
    };

    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();
        if ((!input.trim() && selectedFiles.length === 0) || isLoading) return;

        const hasFiles = selectedFiles.length > 0;
        const userEmail = session?.user?.email || "anonymous@local";

        // Create user message with attachments
        const userMessage: Message = {
            id: Date.now().toString(),
            role: "user",
            content: input.trim(),
            timestamp: new Date(),
            attachments: hasFiles ? selectedFiles.map(f => ({
                url: URL.createObjectURL(f),
                type: f.type.startsWith('image/') ? 'image' as const : 'document' as const,
                filename: f.name,
            })) : undefined,
        };

        setMessages((prev) => [...prev, userMessage]);
        const messageContent = input.trim();
        setInput("");
        setIsLoading(true);
        setStreamingContent("");

        // If has files, save as note first
        if (hasFiles) {
            try {
                const noteContent = messageContent || `Ảnh từ chat - ${new Date().toLocaleString('vi-VN')}`;
                await createNoteWithFiles(noteContent, userEmail, selectedFiles);
                showToastMessage("✅ Đã lưu ảnh vào Ghi chú");
            } catch (error) {
                console.error("Save note error:", error);
            }
        }

        // Clear files
        setSelectedFiles([]);
        setPreviewUrls([]);

        try {
            const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:9001";
            const response = await fetch(`${apiUrl}/api/chat`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-User-Email": userEmail,
                },
                body: JSON.stringify({
                    message: messageContent || "Xem ảnh đính kèm",
                    session_id: userEmail,
                    user_email: userEmail,
                    stream: true,
                    mode: "AGENT",
                }),
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const reader = response.body?.getReader();
            const decoder = new TextDecoder();
            let fullContent = "";

            if (reader) {
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;

                    const chunk = decoder.decode(value);
                    const lines = chunk.split("\n");

                    for (const line of lines) {
                        if (line.startsWith("data: ")) {
                            try {
                                const data = JSON.parse(line.slice(6));
                                if (data.token) {
                                    fullContent += data.token;
                                    setStreamingContent(fullContent);
                                }
                                if (data.done && data.full_response) {
                                    fullContent = data.full_response;
                                }
                            } catch {
                                // Ignore parse errors
                            }
                        }
                    }
                }
            }

            const assistantMessage: Message = {
                id: Date.now().toString(),
                role: "assistant",
                content: fullContent,
                timestamp: new Date(),
            };

            setMessages((prev) => [...prev, assistantMessage]);
            setStreamingContent("");
        } catch (error) {
            console.error("Chat error:", error);
            const errorMessage: Message = {
                id: Date.now().toString(),
                role: "assistant",
                content: "❌ Xin lỗi, đã xảy ra lỗi khi xử lý. Vui lòng thử lại.",
                timestamp: new Date(),
            };
            setMessages((prev) => [...prev, errorMessage]);
        } finally {
            setIsLoading(false);
        }
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSubmit(e as unknown as FormEvent);
        }
    };

    const formatTime = (date: Date) => {
        return date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
    };

    return (
        <div className="flex h-screen" style={{ background: '#F8F9FB' }}>
            {/* Hidden file input */}
            <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="image/*,.pdf,.doc,.docx,.xls,.xlsx"
                className="hidden"
                onChange={handleFileSelect}
            />

            {/* Main Chat Area */}
            <div className="flex-1 flex flex-col">
                {/* Header */}
                <header className="flex items-center justify-between px-6 py-4" style={{ background: '#fff', borderBottom: '1px solid #F1F2F6' }}>
                    <div className="flex items-center gap-4">
                        <div
                            className="w-12 h-12 rounded-full flex items-center justify-center"
                            style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                        >
                            <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                            </svg>
                        </div>
                        <div>
                            <h6 className="font-semibold text-base" style={{ color: '#0A0A0A' }}>AI Assistant</h6>
                            <div className="flex items-center gap-2">
                                <span className="w-2 h-2 rounded-full" style={{ background: '#01B81A' }}></span>
                                <span className="text-xs" style={{ color: '#01B81A' }}>Đang hoạt động</span>
                            </div>
                        </div>
                    </div>

                    <div className="flex items-center gap-3">
                        <a href="/notes" className="flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium" style={{ background: 'rgba(130,49,211,0.08)', color: '#8231D3' }}>
                            📝 Notes
                        </a>
                        <a href="/tasks" className="flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium" style={{ background: 'rgba(130,49,211,0.08)', color: '#8231D3' }}>
                            📋 Tasks
                        </a>
                    </div>
                </header>

                {/* Chat Messages */}
                <div className="flex-1 overflow-y-auto px-6 py-6" style={{ background: '#fff' }}>
                    <div className="max-w-4xl mx-auto">
                        {/* Welcome State */}
                        {messages.length === 0 && !streamingContent && (
                            <div className="text-center py-16">
                                <div
                                    className="inline-flex items-center justify-center w-20 h-20 rounded-full mb-6"
                                    style={{ background: 'rgba(130,49,211,0.08)' }}
                                >
                                    <svg className="w-10 h-10" style={{ color: '#8231D3' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                                    </svg>
                                </div>
                                <h5 className="text-xl font-semibold mb-2" style={{ color: '#0A0A0A' }}>Xin chào! 👋</h5>
                                <p className="max-w-md mx-auto" style={{ color: '#747474' }}>
                                    Tôi có thể giúp bạn quản lý ghi chú, công việc, tìm kiếm sản phẩm và nhiều hơn nữa.
                                </p>

                                {/* Quick Actions */}
                                <div className="flex flex-wrap justify-center gap-3 mt-8">
                                    <button
                                        onClick={() => setInput("Ghi chú mới: ")}
                                        className="px-4 py-2 rounded-lg text-sm"
                                        style={{ background: 'rgba(1,184,26,0.08)', color: '#01B81A' }}
                                    >
                                        ➕ Tạo ghi chú
                                    </button>
                                    <button
                                        onClick={() => fileInputRef.current?.click()}
                                        className="px-4 py-2 rounded-lg text-sm"
                                        style={{ background: 'rgba(130,49,211,0.08)', color: '#8231D3' }}
                                    >
                                        📷 Upload ảnh
                                    </button>
                                    <button
                                        onClick={() => setInput("Tạo task: ")}
                                        className="px-4 py-2 rounded-lg text-sm"
                                        style={{ background: 'rgba(88,64,255,0.08)', color: '#5840FF' }}
                                    >
                                        📋 Tạo công việc
                                    </button>
                                    <button
                                        onClick={() => setInput("Tìm sản phẩm ")}
                                        className="px-4 py-2 rounded-lg text-sm"
                                        style={{ background: 'rgba(250,139,12,0.08)', color: '#FA8B0C' }}
                                    >
                                        🔍 Tìm sản phẩm
                                    </button>
                                </div>
                            </div>
                        )}

                        {/* Messages */}
                        <div className="space-y-6">
                            {messages.map((message) => (
                                <div key={message.id}>
                                    {message.role === "user" ? (
                                        /* User Message - Right aligned */
                                        <div className="flex justify-end">
                                            <div className="max-w-[80%]">
                                                <div className="flex items-center justify-end gap-2 mb-2">
                                                    <button
                                                        onClick={() => handleSaveAsNote(message)}
                                                        className="opacity-0 hover:opacity-100 transition-opacity text-xs px-2 py-1 rounded"
                                                        style={{ background: 'rgba(130,49,211,0.1)', color: '#8231D3' }}
                                                        title="Lưu thành ghi chú"
                                                    >
                                                        📝 Lưu
                                                    </button>
                                                    <span className="text-xs" style={{ color: '#747474' }}>{formatTime(message.timestamp)}</span>
                                                </div>
                                                <div
                                                    className="rounded-xl px-5 py-4"
                                                    style={{
                                                        background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)',
                                                        borderRadius: '15px 15px 0 15px'
                                                    }}
                                                >
                                                    {message.content && (
                                                        <p className="text-white whitespace-pre-wrap">{message.content}</p>
                                                    )}
                                                    {message.attachments && message.attachments.length > 0 && (
                                                        <div className="mt-2">
                                                            <ChatImageDisplay attachments={message.attachments} />
                                                        </div>
                                                    )}
                                                </div>
                                            </div>
                                        </div>
                                    ) : (
                                        /* Assistant Message - Left aligned with avatar */
                                        <div className="flex gap-4">
                                            <div
                                                className="w-11 h-11 rounded-full flex items-center justify-center flex-shrink-0"
                                                style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                                            >
                                                <span className="text-white text-lg">🤖</span>
                                            </div>
                                            <div className="max-w-[80%]">
                                                <div className="flex items-center gap-2 mb-2">
                                                    <span className="font-medium text-sm" style={{ color: '#0A0A0A' }}>AI Assistant</span>
                                                    <span className="text-xs" style={{ color: '#747474' }}>{formatTime(message.timestamp)}</span>
                                                    <button
                                                        onClick={() => handleSaveAsNote(message)}
                                                        className="opacity-60 hover:opacity-100 transition-opacity text-xs px-2 py-1 rounded ml-2"
                                                        style={{ background: 'rgba(130,49,211,0.1)', color: '#8231D3' }}
                                                        title="Lưu thành ghi chú"
                                                    >
                                                        📝 Lưu
                                                    </button>
                                                </div>
                                                <div
                                                    className="rounded-xl px-5 py-4"
                                                    style={{
                                                        background: '#F8F9FB',
                                                        borderRadius: '15px 15px 15px 0'
                                                    }}
                                                >
                                                    <div className="prose prose-sm max-w-none" style={{ color: '#404040' }}>
                                                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                                            {message.content}
                                                        </ReactMarkdown>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    )}
                                </div>
                            ))}

                            {/* Streaming Content */}
                            {streamingContent && (
                                <div className="flex gap-4">
                                    <div
                                        className="w-11 h-11 rounded-full flex items-center justify-center flex-shrink-0"
                                        style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                                    >
                                        <span className="text-white text-lg">🤖</span>
                                    </div>
                                    <div className="max-w-[80%]">
                                        <div className="flex items-center gap-2 mb-2">
                                            <span className="font-medium text-sm" style={{ color: '#0A0A0A' }}>AI Assistant</span>
                                        </div>
                                        <div
                                            className="rounded-xl px-5 py-4"
                                            style={{ background: '#F8F9FB', borderRadius: '15px 15px 15px 0' }}
                                        >
                                            <div className="prose prose-sm max-w-none" style={{ color: '#404040' }}>
                                                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                                    {streamingContent}
                                                </ReactMarkdown>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Typing Indicator */}
                            {isLoading && !streamingContent && (
                                <div className="flex gap-4">
                                    <div
                                        className="w-11 h-11 rounded-full flex items-center justify-center flex-shrink-0"
                                        style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                                    >
                                        <span className="text-white text-lg">🤖</span>
                                    </div>
                                    <div
                                        className="rounded-xl px-5 py-4"
                                        style={{ background: '#F8F9FB', borderRadius: '15px 15px 15px 0' }}
                                    >
                                        <div className="flex items-center gap-2">
                                            <div className="flex gap-1">
                                                <span className="w-2 h-2 rounded-full animate-bounce" style={{ background: '#8231D3', animationDelay: '0ms' }} />
                                                <span className="w-2 h-2 rounded-full animate-bounce" style={{ background: '#8231D3', animationDelay: '150ms' }} />
                                                <span className="w-2 h-2 rounded-full animate-bounce" style={{ background: '#8231D3', animationDelay: '300ms' }} />
                                            </div>
                                            <span className="text-sm" style={{ color: '#747474' }}>Đang nhập...</span>
                                        </div>
                                    </div>
                                </div>
                            )}
                        </div>

                        <div ref={messagesEndRef} />
                    </div>
                </div>

                {/* File Preview */}
                <ChatFilePreview
                    files={selectedFiles}
                    previewUrls={previewUrls}
                    onRemove={removeFile}
                />

                {/* Input Area */}
                <div className="px-6 py-5" style={{ background: '#fff', borderTop: '1px solid #F1F2F6' }}>
                    <form onSubmit={handleSubmit} className="max-w-4xl mx-auto">
                        <div className="flex items-end gap-4">
                            <div
                                className="flex-1 flex items-center gap-3 px-5 py-3 rounded-xl"
                                style={{ background: '#F8F9FB' }}
                            >
                                {/* Emoji Button */}
                                <button type="button" style={{ color: '#747474' }}>
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.828 14.828a4 4 0 01-5.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </button>

                                {/* Input */}
                                <textarea
                                    ref={inputRef}
                                    value={input}
                                    onChange={(e) => setInput(e.target.value)}
                                    onKeyDown={handleKeyDown}
                                    placeholder={selectedFiles.length > 0 ? "Thêm mô tả cho ảnh..." : "Nhập tin nhắn..."}
                                    disabled={isLoading}
                                    rows={1}
                                    className="flex-1 bg-transparent resize-none focus:outline-none max-h-32"
                                    style={{ color: '#404040' }}
                                />

                                {/* Attachment Button */}
                                <button
                                    type="button"
                                    onClick={() => fileInputRef.current?.click()}
                                    className={selectedFiles.length > 0 ? 'relative' : ''}
                                    style={{ color: selectedFiles.length > 0 ? '#8231D3' : '#747474' }}
                                >
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
                                    </svg>
                                    {selectedFiles.length > 0 && (
                                        <span
                                            className="absolute -top-2 -right-2 w-4 h-4 rounded-full text-xs flex items-center justify-center text-white"
                                            style={{ background: '#8231D3', fontSize: '10px' }}
                                        >
                                            {selectedFiles.length}
                                        </span>
                                    )}
                                </button>
                            </div>

                            {/* Send Button */}
                            <button
                                type="submit"
                                disabled={isLoading || (!input.trim() && selectedFiles.length === 0)}
                                className="w-12 h-12 rounded-full flex items-center justify-center text-white disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                                style={{ background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)' }}
                            >
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                                </svg>
                            </button>
                        </div>
                    </form>
                </div>
            </div>

            {/* Save Note Modal */}
            <SaveNoteModal
                isOpen={showSaveNoteModal}
                onClose={() => setShowSaveNoteModal(false)}
                message={messageToSave}
                userEmail={session?.user?.email || "anonymous@local"}
                onSuccess={() => showToastMessage("✅ Đã lưu ghi chú thành công!")}
            />

            {/* Toast */}
            {showToast && (
                <div
                    className="fixed bottom-24 left-1/2 -translate-x-1/2 px-6 py-3 rounded-lg shadow-lg z-50"
                    style={{ background: '#0A0A0A', color: '#fff' }}
                >
                    {toastMessage}
                </div>
            )}
        </div>
    );
}
