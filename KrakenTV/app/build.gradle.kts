plugins {
    id("com.android.application")
}

android {
    namespace = "com.kraken.tv"
    compileSdk = 37

    buildFeatures {
        buildConfig = true
    }

    defaultConfig {
        applicationId = "com.kraken.tv"
        minSdk = 24
        targetSdk = 34
        versionCode = 20
        versionName = "5.0.2.44.20"
    }

    flavorDimensions += "formFactor"
    productFlavors {
        create("tv") {
            dimension = "formFactor"
            versionCode = 20020
            versionName = "5.0.2.44.20-tv"
            buildConfigField("boolean", "IS_TV_FLAVOR", "true")
            ndk {
                abiFilters.clear()
                abiFilters += "armeabi-v7a"
            }
        }
        create("mobile") {
            dimension = "formFactor"
            versionCode = 10020
            versionName = "5.0.2.44.20-mobile"
            buildConfigField("boolean", "IS_TV_FLAVOR", "false")
            ndk {
                abiFilters.clear()
                abiFilters += listOf("arm64-v8a", "armeabi-v7a")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}

dependencies {
    implementation("androidx.leanback:leanback:1.0.0")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.media3:media3-exoplayer:1.4.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.4.1")
    implementation("androidx.media3:media3-ui:1.4.1")
    implementation("com.github.bumptech.glide:glide:4.16.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
