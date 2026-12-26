package com.kraken.tv

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.bumptech.glide.Glide
import java.net.URLEncoder
import java.util.concurrent.Executors

class LoginActivity : Activity() {
    private val executor = Executors.newSingleThreadExecutor()
    private val handler = Handler(Looper.getMainLooper())
    private var qrPollingActive = false
    private var qrDialog: AlertDialog? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_login)
        val server = findViewById<EditText>(R.id.server_url)
        val identity = findViewById<EditText>(R.id.email)
        val password = findViewById<EditText>(R.id.password)
        val error = findViewById<TextView>(R.id.error)
        val btnQrMode = findViewById<Button>(R.id.btn_qr_mode)
        val connect = findViewById<Button>(R.id.connect)

        server.setText(SessionStore.server(this))
        identity.setText(SessionStore.email(this).orEmpty())

        if (server.text.toString().isNotBlank()) {
            if (BuildConfig.IS_TV_FLAVOR) btnQrMode.requestFocus() else identity.requestFocus()
        } else {
            server.requestFocus()
        }

        btnQrMode.setOnClickListener {
            val rawUrl = server.text.toString().trim().trimEnd('/')
            if (rawUrl.isBlank() || (!rawUrl.startsWith("https://") && !rawUrl.startsWith("http://"))) {
                error.text = "Ingresa una URL válida (https://... o http://...)"
                return@setOnClickListener
            }
            error.text = ""
            SessionStore.saveServer(this, rawUrl)
            showNativeQrLoginDialog(rawUrl)
        }

        connect.setOnClickListener {
            val rawUrl = server.text.toString().trim().trimEnd('/')
            if (rawUrl.isBlank() || (!rawUrl.startsWith("https://") && !rawUrl.startsWith("http://"))) {
                error.text = "Ingresa una URL válida (https://... o http://...)"
                return@setOnClickListener
            }
            if (identity.text.toString().isBlank()) {
                SessionStore.saveServer(this, rawUrl)
                showNativeQrLoginDialog(rawUrl)
                return@setOnClickListener
            }
            error.text = ""
            connect.isEnabled = false
            executor.execute {
                try {
                    val response = KrakenApi(this).login(rawUrl, identity.text.toString(), password.text.toString())
                    val token = response.optString("token")
                    if (token.isBlank()) error("El servidor no devolvió una sesión válida")
                    SessionStore.saveLogin(this, rawUrl, identity.text.toString(), token)
                    runOnUiThread { setResult(RESULT_OK); finish() }
                } catch (e: Exception) {
                    runOnUiThread { error.text = e.message ?: "No se pudo conectar"; connect.isEnabled = true }
                }
            }
        }
        password.setOnEditorActionListener { _, _, _ -> connect.performClick(); true }
    }

    private fun showNativeQrLoginDialog(rawUrl: String) {
        stopQrPolling()
        val density = resources.displayMetrics.density
        val pad = (24 * density).toInt()

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(pad, pad, pad, pad)
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#0D131A"))
                cornerRadius = 20f * density
                setStroke((2 * density).toInt(), Color.parseColor("#10B981"))
            }
        }

        val titleView = TextView(this).apply {
            text = if (BuildConfig.IS_TV_FLAVOR) "Vincular Smart TV con QR o Código" else "Vincular Kraken con QR o Código"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            gravity = Gravity.CENTER
        }

        val subtitleView = TextView(this).apply {
            text = "Escanea el QR con tu celular o abre el icono de radar (Kraken Connect) en tu celular/PC e ingresa este código:"
            textSize = 13f
            setTextColor(Color.parseColor("#9CA3AF"))
            gravity = Gravity.CENTER
            setPadding(0, (8 * density).toInt(), 0, (16 * density).toInt())
        }

        val qrImage = ImageView(this).apply {
            val size = (170 * density).toInt()
            layoutParams = LinearLayout.LayoutParams(size, size).apply {
                bottomMargin = (14 * density).toInt()
            }
            setBackgroundColor(Color.WHITE)
            val qrPad = (8 * density).toInt()
            setPadding(qrPad, qrPad, qrPad, qrPad)
        }

        val codeView = TextView(this).apply {
            text = "Generando..."
            textSize = 28f
            setTextColor(Color.parseColor("#10B981"))
            typeface = Typeface.MONOSPACE
            setTypeface(typeface, Typeface.BOLD)
            gravity = Gravity.CENTER
            letterSpacing = 0.25f
            setPadding((20 * density).toInt(), (10 * density).toInt(), (20 * density).toInt(), (10 * density).toInt())
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#050505"))
                cornerRadius = 12f * density
                setStroke((1 * density).toInt(), Color.parseColor("#1F2937"))
            }
        }

        val statusView = TextView(this).apply {
            text = "⏳ Esperando autorización desde tu celular..."
            textSize = 13f
            setTextColor(Color.parseColor("#6EE7B7"))
            gravity = Gravity.CENTER
            setPadding(0, (14 * density).toInt(), 0, (16 * density).toInt())
        }

        val cancelBtn = Button(this).apply {
            text = "Cancelar"
            setTextColor(Color.WHITE)
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#1F2937"))
                cornerRadius = 10f * density
            }
            setOnClickListener {
                stopQrPolling()
                qrDialog?.dismiss()
            }
        }

        container.addView(titleView)
        container.addView(subtitleView)
        container.addView(qrImage)
        container.addView(codeView)
        container.addView(statusView)
        container.addView(cancelBtn)

        val dialog = AlertDialog.Builder(this)
            .setView(container)
            .setOnCancelListener { stopQrPolling() }
            .create()
        dialog.window?.setBackgroundDrawableResource(android.R.color.transparent)
        dialog.show()
        qrDialog = dialog

        executor.execute {
            try {
                val res = KrakenApi(this).initQrLogin(rawUrl)
                val code = res.optString("code")
                val pollToken = res.optString("poll_token")
                val verifyUrl = res.optString("verify_url").ifBlank { "$rawUrl/tv-verify?code=$code" }
                if (code.isBlank()) error("No se pudo generar código QR")
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    codeView.text = code
                    val qrApiUrl = "https://api.qrserver.com/v1/create-qr-code/?size=240x240&margin=10&data=" +
                        URLEncoder.encode(verifyUrl, "UTF-8")
                    Glide.with(this@LoginActivity).load(qrApiUrl).into(qrImage)
                    startQrPolling(rawUrl, code, pollToken, statusView)
                }
            } catch (e: Exception) {
                runOnUiThread {
                    statusView.setTextColor(Color.parseColor("#F87171"))
                    statusView.text = "Error: ${e.message ?: "No se pudo conectar al servidor"}"
                }
            }
        }
    }

    private fun startQrPolling(rawUrl: String, code: String, pollToken: String, statusView: TextView) {
        qrPollingActive = true
        val pollTask = object : Runnable {
            override fun run() {
                if (!qrPollingActive || isFinishing || isDestroyed) return
                executor.execute {
                    try {
                        val res = KrakenApi(this@LoginActivity).pollQrLogin(rawUrl, code, pollToken)
                        val status = res.optString("status")
                        if (status == "approved") {
                            val token = res.optString("token")
                            val user = res.optJSONObject("user")
                            val email = res.optString("email").ifBlank { user?.optString("email").orEmpty() }
                            val username = res.optString("username").ifBlank { user?.optString("username").orEmpty() }
                            val identity = email.ifBlank { username.ifBlank { "tv@kraken.local" } }
                            if (token.isNotBlank()) {
                                SessionStore.saveLogin(this@LoginActivity, rawUrl, identity, token)
                                runOnUiThread {
                                    stopQrPolling()
                                    qrDialog?.dismiss()
                                    Toast.makeText(this@LoginActivity, "¡Pantalla vinculada como ${username.ifBlank { identity }}!", Toast.LENGTH_SHORT).show()
                                    setResult(RESULT_OK)
                                    finish()
                                }
                                return@execute
                            }
                        } else if (status == "expired") {
                            runOnUiThread {
                                stopQrPolling()
                                statusView.setTextColor(Color.parseColor("#F87171"))
                                statusView.text = "Código expirado. Cierra y vuelve a intentar."
                            }
                            return@execute
                        }
                    } catch (_: Exception) {
                    }
                    if (qrPollingActive) {
                        handler.postDelayed(this, 2000L)
                    }
                }
            }
        }
        handler.postDelayed(pollTask, 2000L)
    }

    private fun stopQrPolling() {
        qrPollingActive = false
        handler.removeCallbacksAndMessages(null)
    }

    override fun onDestroy() {
        stopQrPolling()
        qrDialog?.dismiss()
        executor.shutdownNow()
        super.onDestroy()
    }
}
