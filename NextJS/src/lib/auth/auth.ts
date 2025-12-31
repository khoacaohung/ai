import NextAuth from "next-auth";
import OCRMProvider from "./ocrm-provider";

export const authConfig = {
    providers: [
        OCRMProvider({
            clientId: process.env.OCRM_CLIENT_ID || "",
            clientSecret: process.env.OCRM_CLIENT_SECRET || "",
        }),
    ],

    callbacks: {
        async jwt({ token, account, profile }: any) {
            if (account) {
                token.accessToken = account.access_token;
                token.refreshToken = account.refresh_token;
                token.expiresAt = account.expires_at;
                token.roles = profile?.roles || [];
            }
            return token;
        },

        async session({ session, token }: any) {
            session.accessToken = token.accessToken;
            if (session.user) {
                session.user.roles = token.roles;
            }
            return session;
        },
    },

    pages: {
        signIn: "/login",
        error: "/auth/error",
    },

    session: {
        strategy: "jwt" as const,
        maxAge: 30 * 24 * 60 * 60,
    },

    debug: process.env.NODE_ENV === "development",
};

// For middleware authentication check
export const { auth } = NextAuth(authConfig);
