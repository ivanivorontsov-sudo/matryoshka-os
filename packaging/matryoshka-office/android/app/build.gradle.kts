plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "su.matryoshka.office"
    compileSdk = 35
    defaultConfig {
        applicationId = "su.matryoshka.office"
        minSdk = 24
        targetSdk = 35
        versionCode = 130
        versionName = "1.3.0"
        ndk {
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }
    signingConfigs {
        create("release") {
            val ks = file("debug-office.keystore")
            if (ks.exists()) {
                storeFile = ks
                storePassword = "android"
                keyAlias = "office"
                keyPassword = "android"
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            val ks = signingConfigs.findByName("release")
            if (ks != null && ks.storeFile != null && ks.storeFile!!.exists()) {
                signingConfig = ks
            }
        }
        debug {
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        pip {
            install("lxml")
            install("certifi")
            install("python-docx")
            install("openpyxl")
            install("python-pptx")
            install("XlsxWriter")
            install("Pillow")
            install("olefile")
            install("xlrd")
            install("xlwt")
            install("python-dateutil")
            install("et-xmlfile")
            install("typing_extensions")
            install("defusedxml")
        }
    }
}

dependencies {
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
}
