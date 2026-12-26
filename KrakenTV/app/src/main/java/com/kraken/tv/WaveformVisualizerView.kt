package com.kraken.tv

import android.content.Context
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.util.AttributeSet
import android.view.View
import kotlin.math.sin

/**
 * WaveformVisualizerView
 * Visualizador de ondas en tiempo real estilo Kraken Web para Android TV.
 * Dibuja barras verticales redondeadas en gradiente verde esmeralda (#10B981 -> #059669).
 * Cero alocaciones en onDraw() para máximo rendimiento y fluidez en Smart TVs con 1 GB RAM.
 */
class WaveformVisualizerView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val barPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
    }
    private val barRect = RectF()

    private val numBars = 42
    private val barHeights = FloatArray(numBars) { 0.15f }
    private val targetHeights = FloatArray(numBars) { 0.15f }

    private var isPlaying = false
    private var phase = 0f
    private var lastUpdateMs = 0L

    init {
        // Alturas de reposo inicial
        for (i in 0 until numBars) {
            barHeights[i] = 0.12f + (sin(i.toFloat() * 0.3f) * 0.08f)
            targetHeights[i] = barHeights[i]
        }
    }

    fun setPlaying(playing: Boolean) {
        if (isPlaying != playing) {
            isPlaying = playing
            postInvalidateOnAnimation()
        }
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        if (h > 0) {
            // Gradiente esmeralda vertical de arriba a abajo (#10B981 -> #059669)
            barPaint.shader = LinearGradient(
                0f, 0f, 0f, h.toFloat(),
                0xFF10B981.toInt(), 0xFF059669.toInt(),
                Shader.TileMode.CLAMP
            )
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return

        val now = System.currentTimeMillis()
        val dt = if (lastUpdateMs == 0L) 16L else (now - lastUpdateMs).coerceIn(8L, 60L)
        lastUpdateMs = now

        // Animar alturas
        if (isPlaying) {
            phase += (dt * 0.006f)
            for (i in 0 until numBars) {
                // Función armónica rica basada en frecuencias simuladas y fase temporal
                val s1 = sin(phase * 1.5f + i * 0.38f)
                val s2 = sin(phase * 2.7f - i * 0.22f)
                val s3 = sin(phase * 0.8f + i * 0.65f)
                val normalized = ((s1 * 0.45f + s2 * 0.35f + s3 * 0.2f + 1f) / 2f).coerceIn(0.1f, 0.95f)

                targetHeights[i] = normalized
                // Interpolación suave (lerp)
                barHeights[i] += (targetHeights[i] - barHeights[i]) * 0.22f
            }
        } else {
            // Regresar suavemente a reposo bajo
            for (i in 0 until numBars) {
                val resting = 0.08f + (sin(i.toFloat() * 0.25f) * 0.04f)
                barHeights[i] += (resting - barHeights[i]) * 0.12f
            }
        }

        val totalBarWidth = w / numBars
        val barWidth = totalBarWidth * 0.65f
        val gap = totalBarWidth * 0.35f
        val cornerRadius = barWidth / 2f

        for (i in 0 until numBars) {
            val left = i * totalBarWidth + (gap / 2f)
            val right = left + barWidth
            val barH = (h * barHeights[i]).coerceAtLeast(cornerRadius * 2)
            val top = h - barH
            val bottom = h

            barRect.set(left, top, right, bottom)
            canvas.drawRoundRect(barRect, cornerRadius, cornerRadius, barPaint)
        }

        if (isPlaying || barHeights.any { it > 0.14f }) {
            postInvalidateOnAnimation()
        }
    }
}
