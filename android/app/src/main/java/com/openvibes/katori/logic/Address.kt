package com.openvibes.katori.logic

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

object Address {
    /** What was typed, made into the server's address. Null when it can't be one. */
    fun tidy(typed: String): String? {
        var text = typed.trim().trimEnd('/')
        if (text.isEmpty() || text.endsWith(":") || text.any { it.isWhitespace() }) return null
        if (!text.contains("://")) text = "http://$text"
        text = text.removeSuffix("/mcp").removeSuffix("/app").trimEnd('/')
        return text.takeIf { it.toHttpUrlOrNull() != null }
    }

    /** Whether the address stays on a private network (or this device), so plain HTTP to it isn't read on the way. */
    fun isPrivate(address: String): Boolean {
        val host = address.toHttpUrlOrNull()?.host?.lowercase() ?: return false
        val parts = host.split('.')
        val n = parts.mapNotNull { it.toIntOrNull() }
        if (parts.size == 4 && n.size == 4) return when {
            n[0] == 10 || n[0] == 127 -> true
            n[0] == 100 -> n[1] in 64..127
            n[0] == 172 -> n[1] in 16..31
            n[0] == 192 -> n[1] == 168
            else -> false
        }
        if (host.contains(':')) return host == "::1" || host.startsWith("fc") || host.startsWith("fd") || host.startsWith("fe80:")
        // A name without a dot can only be found on the own network.
        return host.endsWith(".ts.net") || host.endsWith(".local") || '.' !in host
    }

    /** Plain HTTP over the open internet: the sign-in page says so. */
    fun isExposed(address: String): Boolean = address.startsWith("http://") && !isPrivate(address)
}
