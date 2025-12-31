"use client";

/**
 * ImageUploader.tsx - Hexadash Theme
 * Component upload hình ảnh với drag & drop
 */

import { useState, useRef, useCallback } from "react";

interface ImageUploaderProps {
    onFilesSelected: (files: File[]) => void;
    maxFiles?: number;
    maxSizeMB?: number;
    acceptTypes?: string[];
    disabled?: boolean;
    className?: string;
}

export default function ImageUploader({
    onFilesSelected,
    maxFiles = 5,
    maxSizeMB = 10,
    acceptTypes = ["image/*"],
    disabled = false,
    className = "",
}: ImageUploaderProps) {
    const [isDragging, setIsDragging] = useState(false);
    const [previews, setPreviews] = useState<{ file: File; url: string }[]>([]);
    const [error, setError] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const maxSizeBytes = maxSizeMB * 1024 * 1024;

    const validateFile = (file: File): string | null => {
        // Check size
        if (file.size > maxSizeBytes) {
            return `File "${file.name}" quá lớn (max ${maxSizeMB}MB)`;
        }

        // Check type
        const isValidType = acceptTypes.some((type) => {
            if (type === "image/*") {
                return file.type.startsWith("image/");
            }
            return file.type === type;
        });

        if (!isValidType) {
            return `File "${file.name}" không được hỗ trợ`;
        }

        return null;
    };

    const processFiles = useCallback(
        (fileList: FileList | File[]) => {
            const files = Array.from(fileList);
            setError(null);

            // Validate max files
            if (previews.length + files.length > maxFiles) {
                setError(`Tối đa ${maxFiles} files`);
                return;
            }

            const validFiles: File[] = [];
            const newPreviews: { file: File; url: string }[] = [];

            for (const file of files) {
                const validationError = validateFile(file);
                if (validationError) {
                    setError(validationError);
                    continue;
                }

                validFiles.push(file);

                // Create preview URL
                if (file.type.startsWith("image/")) {
                    newPreviews.push({
                        file,
                        url: URL.createObjectURL(file),
                    });
                }
            }

            if (validFiles.length > 0) {
                setPreviews((prev) => [...prev, ...newPreviews]);
                onFilesSelected([...previews.map((p) => p.file), ...validFiles]);
            }
        },
        [previews, maxFiles, maxSizeBytes, acceptTypes, onFilesSelected]
    );

    const handleDragEnter = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (!disabled) setIsDragging(true);
    };

    const handleDragLeave = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);
    };

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);

        if (disabled) return;

        const files = e.dataTransfer.files;
        if (files.length > 0) {
            processFiles(files);
        }
    };

    const handleClick = () => {
        if (!disabled) {
            fileInputRef.current?.click();
        }
    };

    const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            processFiles(e.target.files);
        }
    };

    const removePreview = (index: number) => {
        const newPreviews = [...previews];
        URL.revokeObjectURL(newPreviews[index].url);
        newPreviews.splice(index, 1);
        setPreviews(newPreviews);
        onFilesSelected(newPreviews.map((p) => p.file));
    };

    const clearAll = () => {
        previews.forEach((p) => URL.revokeObjectURL(p.url));
        setPreviews([]);
        onFilesSelected([]);
        setError(null);
    };

    return (
        <div className={`image-uploader ${className}`}>
            {/* Drop zone - Hexadash Style */}
            <div
                onClick={handleClick}
                onDragEnter={handleDragEnter}
                onDragLeave={handleDragLeave}
                onDragOver={handleDragOver}
                onDrop={handleDrop}
                className={`upload-zone ${isDragging ? "dragging" : ""}`}
                style={{
                    opacity: disabled ? 0.5 : 1,
                    cursor: disabled ? "not-allowed" : "pointer",
                }}
            >
                <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept={acceptTypes.join(",")}
                    onChange={handleInputChange}
                    className="hidden"
                    disabled={disabled}
                />

                <div className="flex flex-col items-center gap-3">
                    <div
                        className="w-14 h-14 rounded-xl flex items-center justify-center"
                        style={{ background: 'var(--primary-transparent)' }}
                    >
                        <svg
                            className="w-7 h-7"
                            style={{ color: 'var(--primary)' }}
                            fill="none"
                            stroke="currentColor"
                            viewBox="0 0 24 24"
                        >
                            <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={1.5}
                                d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"
                            />
                        </svg>
                    </div>
                    <p style={{ color: 'var(--body)' }}>
                        Kéo thả ảnh hoặc{" "}
                        <span style={{ color: 'var(--primary)', fontWeight: 500 }}>
                            chọn từ máy
                        </span>
                    </p>
                    <p className="text-xs" style={{ color: 'var(--light)' }}>
                        Tối đa {maxFiles} files, mỗi file ≤ {maxSizeMB}MB
                    </p>
                </div>
            </div>

            {/* Error message */}
            {error && (
                <div
                    className="mt-3 flex items-center gap-2 text-sm"
                    style={{ color: 'var(--danger)' }}
                >
                    <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                        <path
                            fillRule="evenodd"
                            d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
                            clipRule="evenodd"
                        />
                    </svg>
                    {error}
                </div>
            )}

            {/* Previews */}
            {previews.length > 0 && (
                <div className="mt-5">
                    <div className="flex items-center justify-between mb-3">
                        <span
                            className="hexadash-badge hexadash-badge-primary"
                        >
                            {previews.length} ảnh đã chọn
                        </span>
                        <button
                            onClick={clearAll}
                            className="text-sm font-medium"
                            style={{ color: 'var(--danger)' }}
                        >
                            Xóa tất cả
                        </button>
                    </div>

                    <div className="grid grid-cols-3 sm:grid-cols-4 gap-3">
                        {previews.map((preview, index) => (
                            <div
                                key={index}
                                className="relative aspect-square rounded-lg overflow-hidden group"
                                style={{ border: '1px solid var(--border-regular)' }}
                            >
                                <img
                                    src={preview.url}
                                    alt={preview.file.name}
                                    className="w-full h-full object-cover"
                                />
                                <button
                                    onClick={() => removePreview(index)}
                                    className="absolute top-2 right-2 w-6 h-6 rounded-full flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                                    style={{
                                        background: 'var(--danger)',
                                        color: '#fff'
                                    }}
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
                                            d="M6 18L18 6M6 6l12 12"
                                        />
                                    </svg>
                                </button>
                                <div
                                    className="absolute bottom-0 left-0 right-0 text-white text-xs p-2 truncate"
                                    style={{ background: 'rgba(0,0,0,0.6)' }}
                                >
                                    {preview.file.name}
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
