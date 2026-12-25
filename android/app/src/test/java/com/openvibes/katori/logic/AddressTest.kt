package com.openvibes.katori.logic

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AddressTest {
    @Test fun `what people type becomes an address`() {
        assertEquals("http://100.64.0.1:8670", Address.tidy(" 100.64.0.1:8670/ "))
        assertEquals("https://my-server.example.ts.net", Address.tidy("https://my-server.example.ts.net/app"))
        assertEquals("http://my-server:8670", Address.tidy("http://my-server:8670/mcp"))
        assertNull(Address.tidy(""))
        assertNull(Address.tidy("my server"))
        assertNull(Address.tidy("http://"))
    }

    @Test fun `private networks and the open internet are told apart`() {
        listOf("100.64.0.1", "100.127.9.9", "10.1.2.3", "172.16.0.1", "172.31.0.1", "192.168.1.20", "127.0.0.1", "x.ts.net", "nas.local", "my-server", "[fd7a::1]")
            .forEach { assertTrue(it, Address.isPrivate("http://$it:8670")) }
        listOf("100.63.0.1", "100.128.0.1", "172.15.0.1", "172.32.0.1", "192.169.0.1", "8.8.8.8", "katori.example.com", "ts.net.example.com", "[2001:db8::1]")
            .forEach { assertFalse(it, Address.isPrivate("http://$it:8670")) }
    }

    @Test fun `only plain http over the open internet is worth a warning`() {
        assertTrue(Address.isExposed("http://katori.example.com"))
        assertFalse(Address.isExposed("https://katori.example.com"))
        assertFalse(Address.isExposed("http://100.64.0.1:8670"))
    }
}
