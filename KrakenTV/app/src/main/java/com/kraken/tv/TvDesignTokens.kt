package com.kraken.tv

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView

/**
 * Tokens de diseño unificados para Android TV (KrakenTV) y Roku (KrakenRoku),
 * garantizando carátulas completas 2:3 (FIT_CENTER) y barras de progreso reciclables.
 */
object TvDesignTokens {
    val BG_CANVAS = Color.parseColor("#05070B")
    val BG_CARD = Color.parseColor("#0F172A")
    val BG_SURFACE = Color.parseColor("#111827")
    val ACCENT_EMERALD = Color.parseColor("#34D399")
    val ACCENT_PRIMARY = Color.parseColor("#10B981")
    val TEXT_PRIMARY = Color.parseColor("#F8FAFC")
    val TEXT_SECONDARY = Color.parseColor("#CBD5E1")
    val TEXT_MUTED = Color.parseColor("#94A3B8")
    val BORDER_SUBTLE = Color.parseColor("#26FFFFFF")

    const val POSTER_ASPECT_RATIO = 2f / 3f
    private const val TAG_PROG_TRACK = "kraken_prog_track"
    private const val TAG_PROG_FILL = "kraken_prog_fill"

    fun dp(ctx: Context, value: Int): Int =
        (value * ctx.resources.displayMetrics.density).toInt()

    /**
     * Crea un contenedor 2:3 reciclable con carátula completa (FIT_CENTER) sobre fondo oscuro
     * y barra de progreso pre-creada oculta por defecto.
     */
    fun createFullPosterContainer(
        ctx: Context,
        widthDp: Int = 148,
        cornerRadiusDp: Int = 10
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
            scaleType = ImageView.ScaleType.FIT_CENTER
            adjustViewBounds = false
        }
        frame.addView(posterIv)

        val track = FrameLayout(ctx).apply {
            tag = TAG_PROG_TRACK
            visibility = View.GONE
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

        val fill = View(ctx).apply {
            tag = TAG_PROG_FILL
            layoutParams = FrameLayout.LayoutParams(dp(ctx, 8), FrameLayout.LayoutParams.MATCH_PARENT)
            background = GradientDrawable().apply {
                setColor(ACCENT_PRIMARY)
                cornerRadius = dp(ctx, 2).toFloat()
            }
        }
        track.addView(fill)
        frame.addView(track)

        return Pair(frame, posterIv)
    }

    /**
     * Actualiza la barra de progreso dentro de un contenedor creado por `createFullPosterContainer`
     * de forma segura durante el reciclado en `onBindViewHolder`.
     */
    fun bindPosterProgress(container: FrameLayout, widthDp: Int, progressPercent: Int) {
        val track = container.findViewWithTag<View>(TAG_PROG_TRACK) ?: return
        val fill = container.findViewWithTag<View>(TAG_PROG_FILL) ?: return
        if (progressPercent in 1..97) {
            val ctx = container.context
            val trackMaxW = (dp(ctx, widthDp) - dp(ctx, 16)).coerceAtLeast(dp(ctx, 12))
            val fillW = (trackMaxW * (progressPercent / 100f)).toInt().coerceIn(dp(ctx, 8), trackMaxW)
            fill.layoutParams = (fill.layoutParams as FrameLayout.LayoutParams).apply {
                width = fillW
            }
            track.visibility = View.VISIBLE
        } else {
            track.visibility = View.GONE
        }
    }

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
