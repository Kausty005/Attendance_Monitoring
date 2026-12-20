package com.attendai.mobile.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val WarmPaper = Color(0xFFFAF7F2)
val WarmSand = Color(0xFFF3ECE3)
val WarmBorder = Color(0xFFE6DDD1)
val InkDark = Color(0xFF141413)
val SlateMuted = Color(0xFF5C5852)
val TerracottaPrimary = Color(0xFFEA580C)
val TerracottaSoft = Color(0xFFFFF4EC)
val TerracottaBorder = Color(0xFFFED7AA)
val TerracottaText = Color(0xFFC2410C)
val SuccessGreen = Color(0xFF15803D)
val SuccessBg = Color(0xFFECFDF5)
val SuccessBorder = Color(0xFFBBF7D0)
val DangerRed = Color(0xFFB91C1C)
val DangerBg = Color(0xFFFEF2F2)
val DangerBorder = Color(0xFFFECACA)

private val AttendAiColorScheme = lightColorScheme(
    primary = TerracottaPrimary,
    onPrimary = Color.White,
    primaryContainer = TerracottaSoft,
    onPrimaryContainer = TerracottaText,
    secondary = InkDark,
    onSecondary = Color.White,
    background = WarmPaper,
    onBackground = InkDark,
    surface = Color.White,
    onSurface = InkDark,
    surfaceVariant = WarmSand,
    onSurfaceVariant = SlateMuted,
    outline = WarmBorder,
    error = DangerRed,
    onError = Color.White,
)

@Composable
fun AttendAiTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = AttendAiColorScheme,
        content = content,
    )
}
