"use client";

/**
 * ChatImageDisplay - Hiển thị images inline trong chat bubbles
 * Grid layout với click to open lightbox
 */

import { useState, useEffect, useCallback } from "react";
import { getFileUrl } from "@/lib/notes-api";

interface ChatAttachment {
    url: string;
    type: 'image' | 'document';
    filename: string;
}

interface ChatImageDisplayProps {
    attachments: ChatAttachment[];
}

// Simple Lightbox cho Chat
function ChatLightbox({
    images,
    currentIndex,
    onClose,
    onNavigate
}: {
    images: { url: string; alt: string }[];
    currentIndex: number;
    onClose: () => void;
    onNavigate: (index: number) => void;
}) {
    const [isLoading, setIsLoading] = useState(true);
    const currentImage = images[currentIndex];

    const goNext = useCallback(() => {
        if (currentIndex < images.length - 1) {
            onNavigate(currentIndex + 1);
            setIsLoading(true);
        }
    }, [currentIndex, images.length, onNavigate]);

    const goPrev = useCallback(() => {
        if (currentIndex > 0) {
            onNavigate(currentIndex - 1);
            setIsLoading(true);
        }
    }, [currentIndex, onNavigate]);

    useEffect(() => {
        const handleKeyDown = (e: KeyboardEvent) => {
            if (e.key === "Escape") onClose();
            if (e.key === "ArrowRight") goNext();
            if (e.key === "ArrowLeft") goPrev();
        };
        window.addEventListener("keydown", handleKeyDown);
        document.body.style.overflow = "hidden";
        return () => {
            window.removeEventListener("keydown", handleKeyDown);
            document.body.style.overflow = "";
        };
    }, [goNext, goPrev, onClose]);

    return (
        <div
            className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center"
            onClick={(e) => e.target === e.currentTarget && onClose()}
        >
            {/* Close */}
            <button
                onClick={onClose}
                className="absolute top-4 right-4 p-2 bg-white/10 hover:bg-white/20 rounded-full z-10"
            >
                <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
            </button>

            {/* Counter */}
            {images.length > 1 && (
                <div className="absolute top-4 left-4 px-3 py-1 bg-black/50 rounded-full text-white text-sm">
                    {currentIndex + 1} / {images.length}
                </div>
            )}

            {/* Nav buttons */}
            {currentIndex > 0 && (
                <button onClick={goPrev} className="absolute left-4 p-3 bg-white/10 hover:bg-white/20 rounded-full z-10">
                    <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                    </svg>
                </button>
            )}
            {currentIndex < images.length - 1 && (
                <button onClick={goNext} className="absolute right-4 p-3 bg-white/10 hover:bg-white/20 rounded-full z-10">
                    <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                    </svg>
                </button>
            )}

            {/* Image */}
            <div className="relative max-w-[90vw] max-h-[90vh]">
                {isLoading && (
                    <div className="absolute inset-0 flex items-center justify-center">
                        <div className="w-10 h-10 border-4 border-white/30 border-t-white rounded-full animate-spin" />
                    </div>
                )}
                <img
                    src={currentImage.url}
                    alt={currentImage.alt}
                    className={`max-w-full max-h-[90vh] object-contain ${isLoading ? 'opacity-0' : 'opacity-100'}`}
                    onLoad={() => setIsLoading(false)}
                />
            </div>

            {/* Filename */}
            <div className="absolute bottom-4 left-0 right-0 text-center">
                <p className="text-white text-sm">{currentImage.alt}</p>
            </div>
        </div>
    );
}

export default function ChatImageDisplay({ attachments }: ChatImageDisplayProps) {
    const [lightboxOpen, setLightboxOpen] = useState(false);
    const [currentIndex, setCurrentIndex] = useState(0);

    // Filter only images
    const images = attachments.filter(a => a.type === 'image');
    const documents = attachments.filter(a => a.type === 'document');

    if (attachments.length === 0) return null;

    const openLightbox = (index: number) => {
        setCurrentIndex(index);
        setLightboxOpen(true);
    };

    // Get grid columns based on image count
    const getGridClass = () => {
        if (images.length === 1) return "grid-cols-1";
        if (images.length === 2) return "grid-cols-2";
        return "grid-cols-3";
    };

    return (
        <div className="mt-3 space-y-2">
            {/* Images Grid */}
            {images.length > 0 && (
                <div className={`grid ${getGridClass()} gap-2`}>
                    {images.map((img, index) => (
                        <div
                            key={index}
                            className="relative cursor-pointer group overflow-hidden rounded-lg"
                            style={{
                                maxHeight: images.length === 1 ? '280px' : '140px',
                            }}
                            onClick={() => openLightbox(index)}
                        >
                            <img
                                src={img.url.startsWith('blob:') || img.url.startsWith('data:') || img.url.startsWith('http') ? img.url : getFileUrl(img.url)}
                                alt={img.filename}
                                className="w-full h-full object-cover transition-transform group-hover:scale-105"
                                loading="lazy"
                                onError={(e) => {
                                    const target = e.target as HTMLImageElement;
                                    target.src = '/placeholder-image.svg';
                                }}
                            />

                            {/* Overlay on hover */}
                            <div
                                className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center"
                                style={{ background: 'rgba(0,0,0,0.3)' }}
                            >
                                <svg className="w-8 h-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0zM10 7v3m0 0v3m0-3h3m-3 0H7" />
                                </svg>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Documents List */}
            {documents.length > 0 && (
                <div className="space-y-1">
                    {documents.map((doc, index) => (
                        <a
                            key={index}
                            href={getFileUrl(doc.url)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-black/5 transition-colors"
                            style={{ background: 'rgba(0,0,0,0.03)' }}
                        >
                            <svg className="w-4 h-4" style={{ color: '#8231D3' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                            </svg>
                            <span className="text-sm truncate" style={{ color: '#404040' }}>
                                {doc.filename}
                            </span>
                            <svg className="w-3 h-3 ml-auto" style={{ color: '#747474' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                            </svg>
                        </a>
                    ))}
                </div>
            )}

            {/* Lightbox */}
            {lightboxOpen && (
                <ChatLightbox
                    images={images.map(img => ({
                        url: img.url.startsWith('blob:') || img.url.startsWith('data:') || img.url.startsWith('http') ? img.url : getFileUrl(img.url),
                        alt: img.filename
                    }))}
                    currentIndex={currentIndex}
                    onClose={() => setLightboxOpen(false)}
                    onNavigate={setCurrentIndex}
                />
            )}
        </div>
    );
}
