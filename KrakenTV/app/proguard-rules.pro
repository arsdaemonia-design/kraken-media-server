# AndroidX libraries provide their own consumer shrinker rules.
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.kraken.tv.** { *; }
