"use client";

import { signIn, useSession } from "next-auth/react";
import { useSearchParams, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

function LoginContent() {
    const { data: session, status } = useSession();
    const searchParams = useSearchParams();
    const router = useRouter();
    const callbackUrl = searchParams.get("callbackUrl") || "/chat";
    const error = searchParams.get("error");
    const [isAutoLogin, setIsAutoLogin] = useState(true);
    const [autoLoginAttempted, setAutoLoginAttempted] = useState(false);

    // Nếu đã login, redirect về chat
    useEffect(() => {
        if (status === "authenticated" && session) {
            router.replace(callbackUrl);
        }
    }, [session, status, router, callbackUrl]);

    // Auto-login: Tự động trigger OAuth flow
    // OCRM sẽ auto-approve nếu user đã đăng nhập
    useEffect(() => {
        if (status === "loading") return;
        if (status === "authenticated") return;
        if (autoLoginAttempted) return;
        if (error) {
            setIsAutoLogin(false);
            return;
        }

        // Đánh dấu đã thử auto-login
        setAutoLoginAttempted(true);

        // Check localStorage xem có skip auto-login không
        const skipAutoLogin = localStorage.getItem("skip_auto_login");
        if (skipAutoLogin === "true") {
            setIsAutoLogin(false);
            return;
        }

        // Tự động trigger OAuth flow
        // Nếu user đã login OCRM, sẽ redirect về mà không cần nhấn
        // Nếu chưa login, sẽ hiện form login OCRM
        console.log("[SSO] Auto-login triggered");
        signIn("ocrm", { callbackUrl, redirect: true });
    }, [status, autoLoginAttempted, error, callbackUrl]);

    // Nếu đang loading hoặc auto-login
    if (status === "loading" || (isAutoLogin && !error && !autoLoginAttempted)) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-indigo-900 via-purple-900 to-pink-800">
                <div className="text-center">
                    <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-white mx-auto mb-4"></div>
                    <p className="text-white/70">Đang kiểm tra đăng nhập OCRM...</p>
                </div>
            </div>
        );
    }

    // Nếu auto-login failed hoặc có lỗi, hiện form login
    return (
        <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-indigo-900 via-purple-900 to-pink-800">
            <div className="max-w-md w-full mx-4">
                {/* Glass card */}
                <div className="backdrop-blur-xl bg-white/10 rounded-3xl shadow-2xl p-8 border border-white/20">
                    {/* Logo */}
                    <div className="text-center mb-8">
                        <div className="inline-flex items-center justify-center w-20 h-20 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 shadow-lg mb-4">
                            <svg
                                className="w-10 h-10 text-white"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                            >
                                <path
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                    strokeWidth={2}
                                    d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"
                                />
                            </svg>
                        </div>
                        <h1 className="text-3xl font-bold text-white mb-2">
                            AI Assistant
                        </h1>
                        <p className="text-white/70">
                            Đăng nhập để tiếp tục
                        </p>
                    </div>

                    {/* Error message */}
                    {error && (
                        <div className="mb-6 p-4 rounded-xl bg-red-500/20 border border-red-500/30">
                            <p className="text-red-200 text-sm text-center">
                                {error === "OAuthCallback"
                                    ? "Lỗi xác thực. Vui lòng thử lại."
                                    : error === "OAuthAccountNotLinked"
                                        ? "Email đã được sử dụng với phương thức đăng nhập khác."
                                        : "Đã xảy ra lỗi. Vui lòng thử lại."}
                            </p>
                        </div>
                    )}

                    {/* Login button */}
                    <button
                        onClick={() => {
                            localStorage.removeItem("skip_auto_login");
                            signIn("ocrm", { callbackUrl });
                        }}
                        className="w-full flex items-center justify-center gap-3 px-6 py-4 bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold rounded-xl hover:from-indigo-600 hover:to-purple-700 transition-all duration-200 shadow-lg hover:shadow-xl hover:scale-[1.02] active:scale-[0.98]"
                    >
                        <svg
                            className="w-5 h-5"
                            fill="none"
                            stroke="currentColor"
                            viewBox="0 0 24 24"
                        >
                            <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={2}
                                d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h7a3 3 0 013 3v1"
                            />
                        </svg>
                        Đăng nhập bằng OCRM
                    </button>

                    {/* Footer */}
                    <p className="mt-8 text-center text-white/50 text-sm">
                        © 2024 Oshima. All rights reserved.
                    </p>
                </div>
            </div>
        </div>
    );
}

export default function LoginPage() {
    return (
        <Suspense fallback={
            <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-indigo-900 via-purple-900 to-pink-800">
                <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-white"></div>
            </div>
        }>
            <LoginContent />
        </Suspense>
    );
}
