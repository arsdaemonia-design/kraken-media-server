package com.kraken.tv

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.PorterDuff
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.util.AttributeSet
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Piezas visuales compartidas por Inicio, detalle y reproductor. */
object TvUi {
    val INK: Int = Color.parseColor("#05070B")
    val PANEL: Int = Color.parseColor("#F20A0F16")
    val GLASS: Int = Color.parseColor("#B30B1218")
    val GLASS_LINE: Int = Color.parseColor("#2EFFFFFF")

    fun dp(ctx: Context, v: Int): Int = (v * ctx.resources.displayMetrics.density).toInt()

    fun rounded(color: Int, radius: Float, strokeWidth: Int = 0, strokeColor: Int = Color.TRANSPARENT) =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = radius
            if (strokeWidth > 0) setStroke(strokeWidth, strokeColor)
        }

    fun text(ctx: Context, value: String, size: Float, color: Int = Color.WHITE, bold: Boolean = false, lines: Int = 1) =
        TextView(ctx).apply {
            text = value
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(typeface, Typeface.BOLD)
            maxLines = lines
            ellipsize = TextUtils.TruncateAt.END
        }

    /** En los extremos de una fila de botones el foco se queda ahí, en vez de saltar a otra fila cercana. */
    fun clampRowFocus(first: View?, last: View?) {
        listOfNotNull(first, last).forEach { if (it.id == View.NO_ID) it.id = View.generateViewId() }
        first?.let { it.nextFocusLeftId = it.id }
        last?.let { it.nextFocusRightId = it.id }
    }

    fun clampRowFocus(row: ViewGroup) = clampRowFocus(row.getChildAt(0), row.getChildAt(row.childCount - 1))

    fun isInside(view: View?, ancestor: View): Boolean {
        var current: View? = view
        while (current != null) {
            if (current === ancestor) return true
            current = current.parent as? View
        }
        return false
    }
}

/** Contenedor cuya altura sale del ancho (2/3 para pósters, 1 para carátulas, 16/9 para fotogramas). */
class AspectFrameLayout(context: Context, private val ratio: Float) : FrameLayout(context) {
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val h = (MeasureSpec.getSize(widthMeasureSpec) / ratio).toInt()
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY))
    }
}

/** Botón redondo con icono y rótulo pequeño debajo; blanco al recibir el foco. */
class RoundIconButton @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : LinearLayout(context, attrs) {
    private val circle = FrameLayout(context)
    private val icon = ImageView(context)
    private val caption = TextView(context)
    private var iconRes = 0

    var accented: Boolean = false
        set(value) { field = value; restyle() }

    init {
        orientation = VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        isFocusable = true
        isClickable = true
        clipChildren = false
        val pad = TvUi.dp(context, 4)
        setPadding(pad, pad, pad, pad)
        icon.scaleType = ImageView.ScaleType.FIT_CENTER
        circle.addView(icon, FrameLayout.LayoutParams(TvUi.dp(context, 20), TvUi.dp(context, 20), Gravity.CENTER))
        addView(circle, LayoutParams(TvUi.dp(context, 44), TvUi.dp(context, 44)))
        caption.textSize = 10.5f
        caption.gravity = Gravity.CENTER
        caption.maxLines = 1
        caption.ellipsize = TextUtils.TruncateAt.END
        caption.setPadding(TvUi.dp(context, 4), TvUi.dp(context, 4), TvUi.dp(context, 4), 0)
        addView(caption, LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        minimumWidth = TvUi.dp(context, 66)
        if (attrs != null) {
            val a = context.obtainStyledAttributes(attrs, intArrayOf(android.R.attr.src, android.R.attr.text))
            val res = a.getResourceId(0, 0)
            val label = a.getString(1).orEmpty()
            a.recycle()
            if (res != 0) set(res, label)
        }
        restyle()
    }

    fun set(res: Int, label: String) {
        if (iconRes != res) {
            iconRes = res
            icon.setImageResource(res)
        }
        // El espacio fino evita que algunas TVs recorten la última letra.
        val shown = "\u2009$label\u2009"
        if (caption.text.toString() != shown) caption.text = shown
        caption.visibility = if (label.isBlank()) View.GONE else View.VISIBLE
        contentDescription = label
    }

    override fun onFocusChanged(gainFocus: Boolean, direction: Int, previouslyFocusedRect: android.graphics.Rect?) {
        super.onFocusChanged(gainFocus, direction, previouslyFocusedRect)
        restyle()
    }

    private fun restyle() {
        val focused = isFocused
        circle.background = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            when {
                focused -> setColor(Color.WHITE)
                accented -> { setColor(Color.parseColor("#3310B981")); setStroke(TvUi.dp(context, 1), TvDesignTokens.ACCENT_PRIMARY) }
                else -> { setColor(Color.parseColor("#33FFFFFF")); setStroke(TvUi.dp(context, 1), Color.parseColor("#1FFFFFFF")) }
            }
        }
        icon.setColorFilter(if (focused) TvUi.INK else if (accented) TvDesignTokens.ACCENT_EMERALD else Color.WHITE, PorterDuff.Mode.SRC_IN)
        caption.setTextColor(if (focused) Color.WHITE else TvDesignTokens.TEXT_SECONDARY)
        val scale = if (focused) 1.08f else 1f
        circle.animate().scaleX(scale).scaleY(scale).setDuration(120).start()
    }
}

/**
 * Panel lateral derecho con filas de opciones. `build` se vuelve a ejecutar con `refresh()`,
 * conservando la fila enfocada.
 */
class SidePanel(
    private val activity: Activity,
    private val title: String,
    private val build: SidePanel.() -> Unit
) {
    private val dialog = Dialog(activity, android.R.style.Theme_Translucent_NoTitleBar)
    private val list = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    private val scroll = ScrollView(activity).apply { isVerticalScrollBarEnabled = false; clipToPadding = false }
    private val rows = mutableListOf<View>()
    private var preferred: View? = null
    var onDismiss: (() -> Unit)? = null
    val isShowing: Boolean get() = dialog.isShowing

    private fun dp(v: Int) = TvUi.dp(activity, v)

    fun show(): SidePanel {
        val screen = activity.resources.displayMetrics.widthPixels
        val width = minOf(dp(390), (screen * 0.92f).toInt())
        val root = FrameLayout(activity).apply { setOnClickListener { dismiss() } }
        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            isClickable = true
            setPadding(dp(22), dp(24), dp(22), dp(16))
            background = TvUi.rounded(TvUi.PANEL, dp(22).toFloat(), dp(1), TvUi.GLASS_LINE)
        }
        card.addView(TvUi.text(activity, title, 21f, bold = true, lines = 2).apply { setPadding(dp(4), 0, 0, dp(10)) })
        scroll.addView(list)
        card.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(card, FrameLayout.LayoutParams(width, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.END).apply {
            setMargins(0, dp(14), dp(14), dp(14))
        })
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE)
        dialog.setContentView(root)
        dialog.window?.apply {
            setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT)
            addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            setDimAmount(0.35f)
        }
        dialog.setOnDismissListener { onDismiss?.invoke() }
        build()
        dialog.show()
        (preferred ?: rows.firstOrNull())?.let { v -> v.post { v.requestFocus() } }
        return this
    }

    fun refresh() {
        if (!dialog.isShowing) return
        val index = rows.indexOfFirst { it.isFocused }
        rows.clear()
        preferred = null
        list.removeAllViews()
        build()
        rows.getOrNull(index.coerceIn(0, (rows.size - 1).coerceAtLeast(0)))?.let { v -> v.post { v.requestFocus() } }
    }

    fun dismiss() { if (dialog.isShowing && !activity.isDestroyed) dialog.dismiss() }

    fun section(label: String) {
        list.addView(TvUi.text(activity, label, 12.5f, TvDesignTokens.ACCENT_EMERALD, bold = true).apply {
            setPadding(dp(4), dp(14), 0, dp(6))
        })
    }

    fun note(value: String, size: Float = 13f, color: Int = TvDesignTokens.TEXT_MUTED) {
        list.addView(TvUi.text(activity, value, size, color, lines = 8).apply { setPadding(dp(4), dp(4), dp(4), dp(8)) })
    }

    fun view(v: View) { list.addView(v) }

    /** `selected`: null = acción simple; true/false = opción con marca. */
    fun option(label: String, detail: String = "", selected: Boolean? = null, iconRes: Int = 0, danger: Boolean = false, onClick: () -> Unit) {
        val row = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            isFocusable = true
            isClickable = true
            setPadding(dp(14), dp(11), dp(14), dp(11))
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(5) }
        }
        val baseText = if (danger) Color.parseColor("#FCA5A5") else Color.WHITE
        var icon: ImageView? = null
        if (iconRes != 0) {
            icon = ImageView(activity).apply { setImageResource(iconRes) }
            row.addView(icon, LinearLayout.LayoutParams(dp(20), dp(20)).apply { rightMargin = dp(12) })
        }
        val texts = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        val main = TvUi.text(activity, label, 15f, baseText, bold = true, lines = 2)
        texts.addView(main)
        val sub = if (detail.isNotBlank()) TvUi.text(activity, detail, 12f, TvDesignTokens.TEXT_MUTED, lines = 2).also { texts.addView(it) } else null
        row.addView(texts, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        val mark = if (selected == true) ImageView(activity).apply { setImageResource(R.drawable.ic_tv_check) }.also {
            row.addView(it, LinearLayout.LayoutParams(dp(18), dp(18)).apply { leftMargin = dp(10) })
        } else null

        fun style(focused: Boolean) {
            row.background = when {
                focused -> TvUi.rounded(Color.WHITE, dp(12).toFloat())
                selected == true -> TvUi.rounded(Color.parseColor("#2610B981"), dp(12).toFloat(), dp(1), Color.parseColor("#6610B981"))
                else -> TvUi.rounded(Color.parseColor("#12FFFFFF"), dp(12).toFloat())
            }
            main.setTextColor(if (focused) TvUi.INK else baseText)
            sub?.setTextColor(if (focused) Color.parseColor("#475569") else TvDesignTokens.TEXT_MUTED)
            icon?.setColorFilter(if (focused) TvUi.INK else baseText, PorterDuff.Mode.SRC_IN)
            mark?.setColorFilter(if (focused) TvUi.INK else TvDesignTokens.ACCENT_EMERALD, PorterDuff.Mode.SRC_IN)
        }
        style(false)
        row.setOnFocusChangeListener { _, f -> style(f) }
        row.setOnClickListener { onClick() }
        list.addView(row)
        rows += row
        if (selected == true && preferred == null) preferred = row
    }

    fun toggle(label: String, on: Boolean, whenOn: String, whenOff: String, onChange: (Boolean) -> Unit) =
        option(label, if (on) whenOn else whenOff, selected = on) { onChange(!on) }
}

/** Teclado en pantalla para escribir el código de una sala con el control remoto. */
class CodePadDialog(private val activity: Activity, private val onCode: (String) -> Unit) {
    fun show() {
        fun dp(v: Int) = TvUi.dp(activity, v)
        val dialog = Dialog(activity, android.R.style.Theme_Translucent_NoTitleBar)
        var code = ""
        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(26), dp(22), dp(26), dp(20))
            background = TvUi.rounded(TvUi.PANEL, dp(22).toFloat(), dp(1), TvUi.GLASS_LINE)
        }
        card.addView(TvUi.text(activity, "Escribe el código de la sala", 19f, bold = true))
        val display = TvUi.text(activity, "", 30f, TvDesignTokens.ACCENT_EMERALD, bold = true).apply {
            gravity = Gravity.CENTER
            letterSpacing = 0.3f
            setPadding(0, dp(10), 0, dp(12))
        }
        fun paint() { display.text = code.padEnd(6, '·') }
        paint()
        card.addView(display, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        fun key(label: String, weight: Float, action: () -> Unit): TextView = TvUi.text(activity, label, 15f, bold = true).apply {
            gravity = Gravity.CENTER
            isFocusable = true
            isClickable = true
            setPadding(0, dp(9), 0, dp(9))
            fun style(f: Boolean) {
                background = TvUi.rounded(if (f) Color.WHITE else Color.parseColor("#1AFFFFFF"), dp(9).toFloat())
                setTextColor(if (f) TvUi.INK else Color.WHITE)
            }
            style(false)
            setOnFocusChangeListener { _, f -> style(f) }
            setOnClickListener { action() }
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight).apply { setMargins(dp(3), dp(3), dp(3), dp(3)) }
        }
        var first: View? = null
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789".chunked(9).forEach { chunk ->
            val row = LinearLayout(activity)
            chunk.forEach { ch ->
                val k = key(ch.toString(), 1f) { if (code.length < 6) { code += ch; paint() } }
                if (first == null) first = k
                row.addView(k)
            }
            card.addView(row)
        }
        val actions = LinearLayout(activity).apply { setPadding(0, dp(8), 0, 0) }
        actions.addView(key("Borrar", 1f) { code = code.dropLast(1); paint() })
        actions.addView(key("Cancelar", 1f) { dialog.dismiss() })
        actions.addView(key("Entrar", 1f) { if (code.length >= 4) { dialog.dismiss(); onCode(code) } })
        card.addView(actions)
        val root = FrameLayout(activity)
        val width = minOf(dp(560), (activity.resources.displayMetrics.widthPixels * 0.94f).toInt())
        root.addView(card, FrameLayout.LayoutParams(width, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER))
        dialog.setContentView(root)
        dialog.window?.apply {
            setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT)
            addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            setDimAmount(0.7f)
        }
        dialog.show()
        first?.requestFocus()
    }
}

/** Muestra un código QR generado en el propio dispositivo: el enlace no sale a ningún servicio externo. */
fun qrImageView(ctx: Context, data: String, sizeDp: Int): ImageView {
    val matrix = QrCode.encode(data)
    val quiet = 3
    val side = (matrix?.size ?: 1) + quiet * 2
    val bmp = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888)
    bmp.eraseColor(Color.WHITE)
    matrix?.forEachIndexed { y, row -> row.forEachIndexed { x, on -> if (on) bmp.setPixel(x + quiet, y + quiet, Color.BLACK) } }
    val px = TvUi.dp(ctx, sizeDp)
    val scaled = Bitmap.createScaledBitmap(bmp, (px / side).coerceAtLeast(1) * side, (px / side).coerceAtLeast(1) * side, false)
    return ImageView(ctx).apply {
        setImageBitmap(scaled)
        scaleType = ImageView.ScaleType.CENTER
        setBackgroundColor(Color.WHITE)
        layoutParams = LinearLayout.LayoutParams(px, px).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            topMargin = TvUi.dp(ctx, 8)
            bottomMargin = TvUi.dp(ctx, 8)
        }
        contentDescription = "Código QR del enlace"
    }
}

/** Enlace con QR para abrirlo desde el celular. */
fun showLinkPanel(activity: Activity, heading: String, url: String, hint: String): SidePanel =
    SidePanel(activity, heading) {
        note("Escanea el código con tu celular para abrirlo o enviarlo.", 14f, Color.WHITE)
        view(qrImageView(activity, url, 210))
        note(url)
        note(hint)
        option("Cerrar") { dismiss() }
    }.show()

/** Barra de avance: la de Android ignora el nivel si su fondo es un degradado simple y sale siempre llena. */
class ProgressStrip(context: Context) : View(context) {
    private val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
    var fraction: Float = 0f
        set(value) { field = value; invalidate() }

    override fun onDraw(canvas: android.graphics.Canvas) {
        val r = height / 2f
        paint.color = Color.parseColor("#B305070B")
        canvas.drawRoundRect(0f, 0f, width.toFloat(), height.toFloat(), r, r, paint)
        paint.color = TvDesignTokens.ACCENT_PRIMARY
        canvas.drawRoundRect(0f, 0f, width * fraction, height.toFloat(), r, r, paint)
    }
}
