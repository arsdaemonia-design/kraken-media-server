package com.kraken.tv

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.os.Build
import android.os.SystemClock
import android.util.AttributeSet
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/**
 * Pantalla de carga de Kraken: logo, texto y tentáculos que asoman por abajo.
 * No toma el foco, así que el menú se puede usar mientras carga.
 */
class TentacleLoadingView @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : FrameLayout(context, attrs) {
    private val message: TextView
    private val slowNotice = Runnable { slowText?.let { message.text = it } }
    private var slowText: String? = null

    init {
        fun dp(v: Int) = TvDesignTokens.dp(context, v)
        setBackgroundColor(TvDesignTokens.BG_CANVAS)
        addView(Tentacles(context), LayoutParams(LayoutParams.MATCH_PARENT, dp(230), Gravity.BOTTOM))
        val box = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
        }
        box.addView(ImageView(context).apply { setImageResource(R.drawable.ic_kraken_icon) }, LinearLayout.LayoutParams(dp(112), dp(112)))
        message = TvUi.text(context, "", 16f, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(message, LinearLayout.LayoutParams(dp(520), LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(14) })
        addView(box, LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER).apply { bottomMargin = dp(50) })
        visibility = GONE
    }

    /** Muestra la carga. Si pasan unos segundos, el texto cambia a [slow]. */
    fun show(text: String, slow: String) {
        removeCallbacks(slowNotice)
        message.text = text
        slowText = slow
        animate().cancel()
        alpha = 1f
        visibility = VISIBLE
        postDelayed(slowNotice, 8_000L)
    }

    fun hide() {
        removeCallbacks(slowNotice)
        if (visibility != VISIBLE) return
        animate().alpha(0f).setDuration(220L).withEndAction { visibility = GONE }.start()
    }

    override fun onDetachedFromWindow() {
        removeCallbacks(slowNotice)
        super.onDetachedFromWindow()
    }

    private class Tentacles(context: Context) : View(context) {
        private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND; style = Paint.Style.STROKE }
        private val fade = Paint()
        private val moves = Build.VERSION.SDK_INT < Build.VERSION_CODES.O || ValueAnimator.areAnimatorsEnabled()
        private val xs = FloatArray(JOINTS + 1)
        private val ys = FloatArray(JOINTS + 1)
        private val dirs = FloatArray(JOINTS + 1)

        override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
            fade.shader = LinearGradient(0f, h * 0.55f, 0f, h.toFloat(), Color.TRANSPARENT, TvDesignTokens.BG_CANVAS, Shader.TileMode.CLAMP)
        }

        override fun onDraw(canvas: Canvas) {
            val time = if (moves) SystemClock.uptimeMillis() / 1000f else 0f
            for (i in ORDER) drawTentacle(canvas, i, time)
            canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), fade)
            // Solo se pide otro cuadro al dibujarse: oculta, la vista no gasta nada.
            if (moves) postInvalidateDelayed(33L)
        }

        private fun drawTentacle(canvas: Canvas, index: Int, time: Float) {
            val back = index % 2 == 1
            val base = height * (if (back) 0.16f else 0.23f)
            val reach = height * (if (back) 0.78f else 1.02f)
            val side = if (index < COUNT / 2f) 1f else -1f
            val middle = abs(index - (COUNT - 1) / 2f) < 1f
            val curl = side * (if (middle) 0.045f else 0.085f)
            var angle = 0f
            xs[0] = width * (0.07f + index * 0.86f / (COUNT - 1))
            ys[0] = height + base * 0.3f
            dirs[0] = 0f
            for (k in 1..JOINTS) {
                val wave = sin(time * 1.7f - k * 0.32f + index * 1.9f) * (0.012f + k * 0.0045f)
                angle += curl * (k / JOINTS.toFloat()) * 1.9f + wave
                val step = reach / JOINTS
                xs[k] = xs[k - 1] + sin(angle) * step
                ys[k] = ys[k - 1] - cos(angle) * step
                dirs[k] = angle
            }
            for (layer in LAYERS) {
                stroke.color = layer.color
                stroke.alpha = if (back) 140 else 255
                for (k in 1..JOINTS) {
                    val w = base * (1f - k / (JOINTS + 2f))
                    val dx = cos(dirs[k]) * w * layer.shift
                    val dy = sin(dirs[k]) * w * layer.shift
                    stroke.strokeWidth = w * layer.width
                    if (layer.dots) {
                        if (k % 2 == 0) canvas.drawCircle(xs[k] + dx, ys[k] + dy, w * 0.13f, stroke.apply { strokeWidth = w * 0.07f })
                    } else {
                        canvas.drawLine(xs[k - 1] + dx, ys[k - 1] + dy, xs[k] + dx, ys[k] + dy, stroke)
                    }
                }
            }
        }
    }

    private class Layer(val color: Int, val width: Float, val shift: Float, val dots: Boolean = false)

    private companion object {
        const val COUNT = 5
        const val JOINTS = 20
        val ORDER = intArrayOf(1, 3, 0, 2, 4)
        val LAYERS = arrayOf(
            Layer(Color.parseColor("#0E1114"), 1f, 0f),
            Layer(Color.parseColor("#171B1F"), 0.72f, 0.12f),
            Layer(Color.parseColor("#22272C"), 0.36f, 0.24f),
            Layer(Color.parseColor("#2F363C"), 0.1f, 0.38f),
            Layer(Color.parseColor("#343B42"), 0f, -0.27f, dots = true),
        )
    }
}
