"use client";

/**
 * ImageLightbox.tsx
 * Modal xem ảnh full size với navigation
 */

import { useState, useEffect, useCallback } from "react";
import type { Attachment } from "@/lib/notes-api";
import { getFileUrl } from "@/lib/notes-api";

interface ImageLightboxProps {
    images: Attachment[];
    initialIndex?: number;
    onClose: () => void;
}

export default function ImageLightbox({
    images,
    initialIndex = 0,
    onClose,
}: ImageLightboxProps) {
    const [currentIndex, setCurrentIndex] = useState(initialIndex);
    const [isLoading, setIsLoading] = useState(true);
    const [isZoomed, setIsZoomed] = useState(false);

    const currentImage = images[currentIndex];

    const goNext = useCallback(() => {
        if (currentIndex < images.length - 1) {
            setCurrentIndex(currentIndex + 1);
            setIsLoading(true);
            setIsZoomed(false);
        }
    }, [currentIndex, images.length]);

    const goPrev = useCallback(() => {
        if (currentIndex > 0) {
            setCurrentIndex(currentIndex - 1);
            setIsLoading(true);
            setIsZoomed(false);
        }
    }, [currentIndex]);

    // Keyboard navigation
    useEffect(() => {
        const handleKeyDown = (e: KeyboardEvent) => {
            switch (e.key) {
                case "Escape":
                    onClose();
                    break;
                case "ArrowRight":
                    goNext();
                    break;
                case "ArrowLeft":
                    goPrev();
                    break;
            }
        };

        window.addEventListener("keydown", handleKeyDown);
        return () => window.removeEventListener("keydown", handleKeyDown);
    }, [goNext, goPrev, onClose]);

    // Lock body scroll
    useEffect(() => {
        document.body.style.overflow = "hidden";
        return () => {
            document.body.style.overflow = "";
        };
    }, []);

    const handleBackdropClick = (e: React.MouseEvent) => {
        if (e.target === e.currentTarget) {
            onClose();
        }
    };

    return (
        <div
            className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center"
            onClick={handleBackdropClick}
        >
            {/* Close button */}
            <button
                onClick={onClose}
                className="absolute top-4 right-4 p-2 bg-white/10 hover:bg-white/20 rounded-full transition-colors z-10"
            >
                <svg
                    className="w-6 h-6 text-white"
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

            {/* Image counter */}
            {images.length > 1 && (
                <div className="absolute top-4 left-4 px-3 py-1 bg-black/50 rounded-full text-white text-sm">
                    {currentIndex + 1} / {images.length}
                </div>
            )}

            {/* Previous button */}
            {currentIndex > 0 && (
                <button
                    onClick={goPrev}
                    className="absolute left-4 p-3 bg-white/10 hover:bg-white/20 rounded-full transition-colors z-10"
                >
                    <svg
                        className="w-6 h-6 text-white"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                    >
                        <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={2}
                            d="M15 19l-7-7 7-7"
                        />
                    </svg>
                </button>
            )}

            {/* Next button */}
            {currentIndex < images.length - 1 && (
                <button
                    onClick={goNext}
                    className="absolute right-4 p-3 bg-white/10 hover:bg-white/20 rounded-full transition-colors z-10"
                >
                    <svg
                        className="w-6 h-6 text-white"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                    >
                        <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={2}
                            d="M9 5l7 7-7 7"
                        />
                    </svg>
                </button>
            )}

            {/* Main image */}
            <div
                className={`
                    relative max-w-[90vw] max-h-[90vh]
                    ${isZoomed ? "cursor-zoom-out" : "cursor-zoom-in"}
                `}
                onClick={() => setIsZoomed(!isZoomed)}
            >
                {/* Loading spinner */}
                {isLoading && (
                    <div className="absolute inset-0 flex items-center justify-center">
                        <div className="w-10 h-10 border-4 border-white/30 border-t-white rounded-full animate-spin" />
                    </div>
                )}

                <img
                    src={getFileUrl(currentImage.url)}
                    alt={currentImage.original_name}
                    className={`
                        max-w-full max-h-[90vh] object-contain transition-transform duration-300
                        ${isZoomed ? "scale-150" : "scale-100"}
                        ${isLoading ? "opacity-0" : "opacity-100"}
                    `}
                    onLoad={() => setIsLoading(false)}
                    draggable={false}
                />
            </div>

            {/* Image info */}
            <div className="absolute bottom-4 left-0 right-0 text-center">
                <p className="text-white text-sm">
                    {currentImage.original_name}
                </p>
                {currentImage.width && currentImage.height && (
                    <p className="text-gray-400 text-xs">
                        {currentImage.width} × {currentImage.height}
                    </p>
                )}
            </div>

            {/* Thumbnails strip */}
            {images.length > 1 && (
                <div className="absolute bottom-16 left-1/2 -translate-x-1/2 flex gap-2 bg-black/50 p-2 rounded-lg max-w-[80vw] overflow-x-auto">
                    {images.map((img, index) => (
                        <button
                            key={index}
                            onClick={() => {
                                setCurrentIndex(index);
                                setIsLoading(true);
                                setIsZoomed(false);
                            }}
                            className={`
                                w-12 h-12 rounded-lg overflow-hidden flex-shrink-0
                                transition-all duration-200
                                ${index === currentIndex
                                    ? "ring-2 ring-white"
                                    : "opacity-60 hover:opacity-100"
                                }
                            `}
                        >
                            <img
                                src={getFileUrl(img.thumbnail_url || img.url)}
                                alt=""
                                className="w-full h-full object-cover"
                            />
                        </button>
                    ))}
                </div>
            )}
        </div>
    );
}
