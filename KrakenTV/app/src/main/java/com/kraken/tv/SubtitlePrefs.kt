package com.kraken.tv

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import androidx.media3.ui.CaptionStyleCompat
import androidx.media3.ui.SubtitleView

/** Preferencias de subtítulos de KrakenTV (archivo propio: sobreviven al cerrar sesión). */
object SubtitlePrefs {
    private const val FILE = "kraken_tv_subtitles"

    private fun prefs(c: Context) = c.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    fun size(c: Context): String = prefs(c).getString("size", "medium") ?: "medium"
    fun style(c: Context): String = prefs(c).getString("style", "outline") ?: "outline"
    fun color(c: Context): String = prefs(c).getString("color", "white") ?: "white"

    fun setSize(c: Context, v: String) = prefs(c).edit().putString("size", v).apply()
    fun setStyle(c: Context, v: String) = prefs(c).edit().putString("style", v).apply()
    fun setColor(c: Context, v: String) = prefs(c).edit().putString("color", v).apply()

    /** Factor sobre el tamaño base de Media3 (el "Mediano" queda 25% más grande que antes). */
    fun factor(size: String): Float = when (size) {
        "small" -> 1.0f
        "large" -> 1.5f
        "xlarge" -> 1.8f
        else -> 1.25f
    }

    private fun foreground(color: String): Int = when (color) {
        "yellow" -> Color.parseColor("#FFE14D")
        "cyan" -> Color.parseColor("#67E8F9")
        "green" -> Color.parseColor("#86EFAC")
        else -> Color.WHITE
    }

    fun captionStyle(c: Context): CaptionStyleCompat {
        val style = style(c)
        var fg = foreground(color(c))
        if (style == "yellow") fg = Color.parseColor("#FFE14D")
        val bgBox = Color.parseColor("#99000000")
        return when (style) {
            "background" -> CaptionStyleCompat(fg, bgBox, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_NONE, Color.BLACK, Typeface.DEFAULT)
            "both" -> CaptionStyleCompat(fg, bgBox, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_OUTLINE, Color.BLACK, Typeface.DEFAULT)
            "shadow" -> CaptionStyleCompat(fg, Color.TRANSPARENT, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_DROP_SHADOW, Color.BLACK, Typeface.DEFAULT)
            "netflix" -> CaptionStyleCompat(fg, Color.TRANSPARENT, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_OUTLINE, Color.BLACK, Typeface.DEFAULT_BOLD)
            else -> CaptionStyleCompat(fg, Color.TRANSPARENT, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_OUTLINE, Color.BLACK, Typeface.DEFAULT)
        }
    }

    fun applyTo(view: SubtitleView?, c: Context) {
        view ?: return
        view.setApplyEmbeddedStyles(false)
        view.setApplyEmbeddedFontSizes(false)
        view.setFractionalTextSize(SubtitleView.DEFAULT_TEXT_SIZE_FRACTION * factor(size(c)))
        view.setBottomPaddingFraction(0.07f)
        view.setStyle(captionStyle(c))
    }
}
