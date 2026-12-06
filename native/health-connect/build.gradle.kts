plugins {
    id("com.android.application") version "8.10.1" apply false
    id("com.android.library") version "8.10.1"
    id("org.jetbrains.kotlin.android") version "2.0.21"
}
android {
    namespace = "dev.somafold.connect"
    compileSdk = 36
    defaultConfig { minSdk = 26 }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
dependencies {
    implementation("androidx.health.connect:connect-client:1.1.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}
