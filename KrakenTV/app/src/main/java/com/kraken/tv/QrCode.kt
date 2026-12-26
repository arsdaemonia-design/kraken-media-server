package com.kraken.tv

/** Codificador QR mínimo: modo byte, corrección M, versiones 1 a 10 (hasta 213 bytes). */
object QrCode {
    // Por versión: codewords de corrección por bloque, bloques grupo 1, datos por bloque, bloques grupo 2 (datos + 1).
    private val SPEC = arrayOf(
        intArrayOf(10, 1, 16, 0), intArrayOf(16, 1, 28, 0), intArrayOf(26, 1, 44, 0), intArrayOf(18, 2, 32, 0),
        intArrayOf(24, 2, 43, 0), intArrayOf(16, 4, 27, 0), intArrayOf(18, 4, 31, 0), intArrayOf(22, 2, 38, 2),
        intArrayOf(22, 3, 36, 2), intArrayOf(26, 4, 43, 1)
    )
    private val ALIGN = arrayOf(
        intArrayOf(), intArrayOf(6, 18), intArrayOf(6, 22), intArrayOf(6, 26), intArrayOf(6, 30), intArrayOf(6, 34),
        intArrayOf(6, 22, 38), intArrayOf(6, 24, 42), intArrayOf(6, 26, 46), intArrayOf(6, 28, 50)
    )
    private val EXP = IntArray(512)
    private val LOG = IntArray(256)

    init {
        var x = 1
        for (i in 0 until 255) {
            EXP[i] = x
            LOG[x] = i
            x = x shl 1
            if (x and 0x100 != 0) x = x xor 0x11D
        }
        for (i in 255 until 512) EXP[i] = EXP[i - 255]
    }

    private fun mul(a: Int, b: Int) = if (a == 0 || b == 0) 0 else EXP[LOG[a] + LOG[b]]

    private fun errorCorrection(data: IntArray, count: Int): IntArray {
        var gen = intArrayOf(1)
        for (i in 0 until count) {
            val next = IntArray(gen.size + 1)
            for (j in gen.indices) {
                next[j] = next[j] xor gen[j]
                next[j + 1] = next[j + 1] xor mul(gen[j], EXP[i])
            }
            gen = next
        }
        val rem = IntArray(data.size + count)
        data.copyInto(rem)
        for (i in data.indices) {
            val factor = rem[i]
            if (factor != 0) for (j in gen.indices) rem[i + j] = rem[i + j] xor mul(gen[j], factor)
        }
        return rem.copyOfRange(data.size, rem.size)
    }

    fun encode(text: String): Array<BooleanArray>? {
        val bytes = text.toByteArray(Charsets.UTF_8)
        for (version in 1..10) {
            val spec = SPEC[version - 1]
            val capacity = spec[1] * spec[2] + spec[3] * (spec[2] + 1)
            val lengthBits = if (version < 10) 8 else 16
            if (4 + lengthBits + bytes.size * 8 <= capacity * 8) return build(bytes, version, spec, capacity, lengthBits)
        }
        return null
    }

    private fun build(bytes: ByteArray, version: Int, spec: IntArray, capacity: Int, lengthBits: Int): Array<BooleanArray> {
        val bits = ArrayList<Boolean>()
        fun put(value: Int, count: Int) { for (i in count - 1 downTo 0) bits += (value shr i) and 1 == 1 }
        put(4, 4)
        put(bytes.size, lengthBits)
        bytes.forEach { put(it.toInt() and 0xFF, 8) }
        put(0, minOf(4, capacity * 8 - bits.size))
        while (bits.size % 8 != 0) bits += false
        var pad = 0xEC
        while (bits.size < capacity * 8) { put(pad, 8); pad = pad xor (0xEC xor 0x11) }
        val data = IntArray(capacity) { i -> (0 until 8).fold(0) { acc, b -> (acc shl 1) or (if (bits[i * 8 + b]) 1 else 0) } }

        val blocks = ArrayList<IntArray>()
        var offset = 0
        for (i in 0 until spec[1] + spec[3]) {
            val len = if (i < spec[1]) spec[2] else spec[2] + 1
            blocks += data.copyOfRange(offset, offset + len)
            offset += len
        }
        val ecc = blocks.map { errorCorrection(it, spec[0]) }
        val stream = ArrayList<Int>()
        for (i in 0..spec[2]) blocks.forEach { if (i < it.size) stream += it[i] }
        for (i in 0 until spec[0]) ecc.forEach { stream += it[i] }

        val size = 17 + version * 4
        val module = Array(size) { BooleanArray(size) }
        val fixed = Array(size) { BooleanArray(size) }
        fun set(x: Int, y: Int, on: Boolean) {
            if (x in 0 until size && y in 0 until size) { module[y][x] = on; fixed[y][x] = true }
        }
        for ((cx, cy) in listOf(3 to 3, size - 4 to 3, 3 to size - 4)) {
            for (dy in -4..4) for (dx in -4..4) {
                val d = maxOf(Math.abs(dx), Math.abs(dy))
                set(cx + dx, cy + dy, d != 2 && d != 4)
            }
        }
        for (i in 8 until size - 8) { set(i, 6, i % 2 == 0); set(6, i, i % 2 == 0) }
        val align = ALIGN[version - 1]
        for (ax in align) for (ay in align) {
            if ((ax == 6 && ay == 6) || (ax == 6 && ay == size - 7) || (ax == size - 7 && ay == 6)) continue
            for (dy in -2..2) for (dx in -2..2) set(ax + dx, ay + dy, maxOf(Math.abs(dx), Math.abs(dy)) != 1)
        }
        // Formato: corrección M (00) con máscara 0.
        var rem = 0
        for (i in 0 until 10) rem = (rem shl 1) xor ((rem ushr 9) * 0x537)
        val format = rem xor 0x5412
        fun bit(i: Int) = (format ushr i) and 1 == 1
        for (i in 0..5) set(8, i, bit(i))
        set(8, 7, bit(6)); set(8, 8, bit(7)); set(7, 8, bit(8))
        for (i in 9 until 15) set(14 - i, 8, bit(i))
        for (i in 0 until 8) set(size - 1 - i, 8, bit(i))
        for (i in 8 until 15) set(8, size - 15 + i, bit(i))
        set(8, size - 8, true)
        if (version >= 7) {
            var r = version
            for (i in 0 until 12) r = (r shl 1) xor ((r ushr 11) * 0x1F25)
            val info = (version shl 12) or r
            for (i in 0 until 18) {
                val on = (info ushr i) and 1 == 1
                set(size - 11 + i % 3, i / 3, on)
                set(i / 3, size - 11 + i % 3, on)
            }
        }
        var index = 0
        var right = size - 1
        while (right >= 1) {
            if (right == 6) right = 5
            for (v in 0 until size) for (j in 0..1) {
                val x = right - j
                val upward = (right + 1) and 2 == 0
                val y = if (upward) size - 1 - v else v
                if (!fixed[y][x]) {
                    val on = index < stream.size * 8 && (stream[index ushr 3] ushr (7 - (index and 7))) and 1 == 1
                    index++
                    module[y][x] = on xor ((x + y) % 2 == 0)
                }
            }
            right -= 2
        }
        return module
    }
}
