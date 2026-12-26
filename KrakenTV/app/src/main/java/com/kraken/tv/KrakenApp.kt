package com.kraken.tv

import android.app.Application

class KrakenApp : Application() {
    override fun onCreate() {
        super.onCreate()
        app = this
        TvRadarManager.init(this)
    }

    companion object { lateinit var app: KrakenApp; private set }
}
