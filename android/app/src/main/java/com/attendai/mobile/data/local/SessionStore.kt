package com.attendai.mobile.data.local

import android.content.Context
import com.attendai.mobile.BuildConfig

data class StoredSession(
    val baseUrl: String,
    val accessToken: String?,
    val userName: String?,
    val userEmail: String?,
    val userRole: String?,
) {
    val isAuthenticated: Boolean
        get() = !accessToken.isNullOrBlank()
}

class SessionStore(context: Context) {
    private val prefs = context.getSharedPreferences("attendai_session", Context.MODE_PRIVATE)

    fun load(): StoredSession {
        return StoredSession(
            baseUrl = normalizeUrl(
                prefs.getString(KEY_BASE_URL, BuildConfig.DEFAULT_BASE_URL)
                    ?: BuildConfig.DEFAULT_BASE_URL
            ),
            accessToken = prefs.getString(KEY_TOKEN, null),
            userName = prefs.getString(KEY_USER_NAME, null),
            userEmail = prefs.getString(KEY_USER_EMAIL, null),
            userRole = prefs.getString(KEY_USER_ROLE, null),
        )
    }

    fun saveBaseUrl(url: String) {
        prefs.edit().putString(KEY_BASE_URL, normalizeUrl(url)).apply()
    }

    fun saveAuth(token: String, name: String, email: String, role: String) {
        prefs.edit()
            .putString(KEY_TOKEN, token)
            .putString(KEY_USER_NAME, name)
            .putString(KEY_USER_EMAIL, email)
            .putString(KEY_USER_ROLE, role)
            .apply()
    }

    fun clearAuth() {
        prefs.edit()
            .remove(KEY_TOKEN)
            .remove(KEY_USER_NAME)
            .remove(KEY_USER_EMAIL)
            .remove(KEY_USER_ROLE)
            .apply()
    }

    companion object {
        private const val KEY_BASE_URL = "base_url"
        private const val KEY_TOKEN = "access_token"
        private const val KEY_USER_NAME = "user_name"
        private const val KEY_USER_EMAIL = "user_email"
        private const val KEY_USER_ROLE = "user_role"

        fun normalizeUrl(raw: String): String {
            val trimmed = raw.trim().trimEnd('/')
            return if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
                trimmed
            } else if (trimmed.isNotEmpty()) {
                "http://$trimmed"
            } else {
                BuildConfig.DEFAULT_BASE_URL
            }
        }
    }
}
