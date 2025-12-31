// OCRM OAuth2 Provider for Frappe/ERPNext
import type { OAuthConfig, OAuthUserConfig } from "next-auth/providers/oauth";

export interface OCRMProfile {
    email: string;
    full_name?: string;
    name?: string;
    sub?: string;
    roles?: string[];
}

const OCRM_BASE_URL = "https://ocrm.oshima.vn";

export default function OCRMProvider<P extends OCRMProfile>(
    options: OAuthUserConfig<P>
): OAuthConfig<P> {
    return {
        id: "ocrm",
        name: "OCRM Oshima",
        type: "oauth",

        // QUAN TRỌNG: Frappe OAuth2 yêu cầu gửi credentials trong body, không dùng Basic Auth
        client: {
            token_endpoint_auth_method: "client_secret_post",
        },

        authorization: {
            url: `${OCRM_BASE_URL}/api/method/frappe.integrations.oauth2.authorize`,
            params: {
                // Loại bỏ 'openid' để OCRM không trả về id_token
                // Chỉ dùng 'all' đủ để lấy user info qua userinfo endpoint
                scope: "all",
                response_type: "code",
            },
        },

        token: {
            url: `${OCRM_BASE_URL}/api/method/frappe.integrations.oauth2.get_token`,
        },

        userinfo: {
            url: `${OCRM_BASE_URL}/api/method/frappe.integrations.oauth2.openid_profile`,
        },

        // FIX: OCRM/Frappe dùng HS256 nhưng NextAuth expect RS256
        // Disable ID token validation, dùng userinfo endpoint thay thế (giống bravo)
        idToken: false,

        // Skip các checks không cần thiết cho Frappe OAuth2
        checks: ["state"],

        profile(profile: any) {
            return {
                id: profile.email || profile.sub || profile.name,
                email: profile.email,
                name: profile.full_name || profile.name || profile.email?.split("@")[0],
                image: null,
            };
        },

        options,
    };
}

