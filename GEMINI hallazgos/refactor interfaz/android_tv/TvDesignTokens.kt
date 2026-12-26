package com.kraken.tv

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView

/**
 * PROPUESTA DE REFACTOR — KrakenTV/app/src/main/java/com/kraken/tv/TvDesignTokens.kt
 *
 * Unifica la identidad visual entre Android TV (KrakenTV) y Roku (KrakenRoku),
 * estilo Prime Video / Moonfin, garantizando siempre CARÁTULAS COMPLETAS 2:3
 * sin recortar ni deformar el arte oficial.
 */
object TvDesignTokens {
    // Paleta cinematográfica unificada con KrakenRoku
    val BG_CANVAS = Color.parseColor("#05070B")
    val BG_CARD = Color.parseColor("#0F172A")
    val BG_SURFACE = Color.parseColor("#111827")
    val ACCENT_EMERALD = Color.parseColor("#34D399")
    val ACCENT_PRIMARY = Color.parseColor("#10B981")
    val TEXT_PRIMARY = Color.parseColor("#F8FAFC")
    val TEXT_SECONDARY = Color.parseColor("#CBD5E1")
    val TEXT_MUTED = Color.parseColor("#94A3B8")
    val BORDER_SUBTLE = Color.parseColor("#26FFFFFF")

    // Proporción estricta 2:3 para carátulas completas (películas y series)
    const val POSTER_ASPECT_RATIO = 2f / 3f

    fun dp(ctx: Context, value: Int): Int =
        (value * ctx.resources.displayMetrics.density).toInt()

    /**
     * Crea un contenedor 2:3 para póster que muestra la CARÁTULA COMPLETA (FIT_CENTER)
     * sobre fondo oscuro con esquinas redondeadas, evitando recortes de títulos o bordes
     * que ocurren con CENTER_CROP.
     */
    fun createFullPosterContainer(
        ctx: Context,
        widthDp: Int = 148,
        cornerRadiusDp: Int = 10,
        progressPercent: Int = 0
    ): Pair<FrameLayout, ImageView> {
        val w = dp(ctx, widthDp)
        val h = (w / POSTER_ASPECT_RATIO).toInt()

        val frame = FrameLayout(ctx).apply {
            layoutParams = FrameLayout.LayoutParams(w, h)
            background = GradientDrawable().apply {
                setColor(BG_CARD)
                cornerRadius = dp(ctx, cornerRadiusDp).toFloat()
            }
            clipToOutline = true
        }

        val posterIv = ImageView(ctx).apply {
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
            // CARÁTULA COMPLETA: nunca recortar
            scaleType = ImageView.ScaleType.FIT_CENTER
            adjustViewBounds = false
        }
        frame.addView(posterIv)

        // Barra de progreso inferior estilo Prime Video / Moonfin
        if (progressPercent in 1..97) {
            val track = FrameLayout(ctx).apply {
                layoutParams = FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT,
                    dp(ctx, 4),
                    Gravity.BOTTOM
                ).apply {
                    marginStart = dp(ctx, 8)
                    marginEnd = dp(ctx, 8)
                    bottomMargin = dp(ctx, 8)
                }
                background = GradientDrawable().apply {
                    setColor(Color.parseColor("#B30F172A"))
                    cornerRadius = dp(ctx, 2).toFloat()
                }
            }

            val fillWidth = ((w - dp(ctx, 16)) * (progressPercent / 100f)).toInt().coerceAtLeast(dp(ctx, 8))
            val fill = View(ctx).apply {
                layoutParams = FrameLayout.LayoutParams(fillWidth, FrameLayout.LayoutParams.MATCH_PARENT)
                background = GradientDrawable().apply {
                    setColor(ACCENT_PRIMARY)
                    cornerRadius = dp(ctx, 2).toFloat()
                }
            }
            track.addView(fill)
            frame.addView(track)
        }

        return Pair(frame, posterIv)
    }

    /**
     * Drawable de borde de foco limpio (esmeralda brillante cuando tiene foco, sutil en reposo).
     */
    fun makePosterBorderDrawable(ctx: Context, focused: Boolean, cornerRadiusDp: Int = 12): GradientDrawable {
        return GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = dp(ctx, cornerRadiusDp).toFloat()
            if (focused) {
                setStroke(dp(ctx, 3), ACCENT_EMERALD)
            } else {
                setStroke(dp(ctx, 1), BORDER_SUBTLE)
            }
        }
    }
}
