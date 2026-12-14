package vn.edu.hust.seee.smarthome.ui.main

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import kotlin.math.cos
import kotlin.math.sin

@Composable
internal fun LineIcon(
  kind: String,
  tint: Color,
  sizeDp: Int = 20,
  modifier: Modifier = Modifier,
) {
  Canvas(modifier = modifier.size(sizeDp.dp)) {
    val sw = 1.8.dp.toPx()
    val stroke = Stroke(width = sw, cap = StrokeCap.Round, join = StrokeJoin.Round)
    val w = size.width
    val h = size.height
    when (kind) {
      "home" -> {
        val p = Path().apply {
          moveTo(w * 0.14f, h * 0.45f)
          lineTo(w * 0.50f, h * 0.15f)
          lineTo(w * 0.86f, h * 0.45f)
          lineTo(w * 0.86f, h * 0.85f)
          lineTo(w * 0.14f, h * 0.85f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
      }
      "grid" -> {
        val s = w * 0.30f
        drawRoundRect(tint, Offset(w * 0.14f, h * 0.14f), Size(s, s), CornerRadius(3f, 3f), stroke)
        drawRoundRect(tint, Offset(w * 0.56f, h * 0.14f), Size(s, s), CornerRadius(3f, 3f), stroke)
        drawRoundRect(tint, Offset(w * 0.14f, h * 0.56f), Size(s, s), CornerRadius(3f, 3f), stroke)
        drawRoundRect(tint, Offset(w * 0.56f, h * 0.56f), Size(s, s), CornerRadius(3f, 3f), stroke)
      }
      "mic" -> {
        drawRoundRect(
          color = tint,
          topLeft = Offset(w * 0.36f, h * 0.14f),
          size = Size(w * 0.28f, h * 0.44f),
          cornerRadius = CornerRadius(w * 0.14f, w * 0.14f),
          style = stroke,
        )
        drawArc(
          color = tint,
          startAngle = 0f,
          sweepAngle = 180f,
          useCenter = false,
          topLeft = Offset(w * 0.22f, h * 0.28f),
          size = Size(w * 0.56f, h * 0.44f),
          style = stroke,
        )
        drawLine(tint, Offset(w * 0.50f, h * 0.72f), Offset(w * 0.50f, h * 0.88f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "user" -> {
        drawCircle(tint, radius = w * 0.18f, center = Offset(w * 0.50f, h * 0.34f), style = stroke)
        drawArc(
          color = tint,
          startAngle = 180f,
          sweepAngle = 180f,
          useCenter = false,
          topLeft = Offset(w * 0.20f, h * 0.58f),
          size = Size(w * 0.60f, h * 0.48f),
          style = stroke,
        )
      }
      "chevron_left" -> {
        val p = Path().apply {
          moveTo(w * 0.62f, h * 0.22f)
          lineTo(w * 0.34f, h * 0.50f)
          lineTo(w * 0.62f, h * 0.78f)
        }
        drawPath(p, color = tint, style = stroke)
      }
      "chevron_right" -> {
        val p = Path().apply {
          moveTo(w * 0.38f, h * 0.22f)
          lineTo(w * 0.66f, h * 0.50f)
          lineTo(w * 0.38f, h * 0.78f)
        }
        drawPath(p, color = tint, style = stroke)
      }
      "chevron_down" -> {
        val p = Path().apply {
          moveTo(w * 0.24f, h * 0.38f)
          lineTo(w * 0.50f, h * 0.64f)
          lineTo(w * 0.76f, h * 0.38f)
        }
        drawPath(p, color = tint, style = stroke)
      }
      "x", "close" -> {
        drawLine(tint, Offset(w * 0.25f, h * 0.25f), Offset(w * 0.75f, h * 0.75f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.75f, h * 0.25f), Offset(w * 0.25f, h * 0.75f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "qr_code", "scan" -> {
        val s = w * 0.28f
        drawRoundRect(tint, Offset(w * 0.14f, h * 0.14f), Size(s, s), CornerRadius(2f, 2f), stroke)
        drawRoundRect(tint, Offset(w * 0.58f, h * 0.14f), Size(s, s), CornerRadius(2f, 2f), stroke)
        drawRoundRect(tint, Offset(w * 0.14f, h * 0.58f), Size(s, s), CornerRadius(2f, 2f), stroke)
        drawLine(tint, Offset(w * 0.58f, h * 0.72f), Offset(w * 0.86f, h * 0.72f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "shield" -> {
        val p = Path().apply {
          moveTo(w * 0.50f, h * 0.14f)
          lineTo(w * 0.82f, h * 0.26f)
          lineTo(w * 0.82f, h * 0.54f)
          lineTo(w * 0.50f, h * 0.86f)
          lineTo(w * 0.18f, h * 0.54f)
          lineTo(w * 0.18f, h * 0.26f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
      }
      "clock" -> {
        drawCircle(tint, radius = w * 0.36f, center = Offset(w * 0.50f, h * 0.50f), style = stroke)
        drawLine(tint, Offset(w * 0.50f, h * 0.30f), Offset(w * 0.50f, h * 0.50f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.50f, h * 0.50f), Offset(w * 0.64f, h * 0.58f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "door" -> {
        drawRoundRect(tint, Offset(w * 0.24f, h * 0.14f), Size(w * 0.52f, h * 0.72f), CornerRadius(3f, 3f), stroke)
        drawCircle(tint, radius = sw * 0.7f, center = Offset(w * 0.62f, h * 0.50f))
      }
      "drop" -> {
        val p = Path().apply {
          moveTo(w * 0.50f, h * 0.16f)
          lineTo(w * 0.76f, h * 0.56f)
          lineTo(w * 0.50f, h * 0.84f)
          lineTo(w * 0.24f, h * 0.56f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
      }
      "speaker", "volume" -> {
        val p = Path().apply {
          moveTo(w * 0.16f, h * 0.38f)
          lineTo(w * 0.34f, h * 0.38f)
          lineTo(w * 0.54f, h * 0.20f)
          lineTo(w * 0.54f, h * 0.80f)
          lineTo(w * 0.34f, h * 0.62f)
          lineTo(w * 0.16f, h * 0.62f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
        drawArc(
          color = tint,
          startAngle = -45f,
          sweepAngle = 90f,
          useCenter = false,
          topLeft = Offset(w * 0.50f, h * 0.32f),
          size = Size(w * 0.24f, h * 0.36f),
          style = stroke,
        )
        drawArc(
          color = tint,
          startAngle = -50f,
          sweepAngle = 100f,
          useCenter = false,
          topLeft = Offset(w * 0.56f, h * 0.20f),
          size = Size(w * 0.32f, h * 0.60f),
          style = stroke,
        )
      }
      "bell" -> {
        drawArc(tint, 180f, 180f, false, Offset(w * 0.24f, h * 0.18f), Size(w * 0.52f, h * 0.52f), style = stroke)
        drawLine(tint, Offset(w * 0.18f, h * 0.70f), Offset(w * 0.82f, h * 0.70f), strokeWidth = sw, cap = StrokeCap.Round)
        drawArc(tint, 0f, 180f, false, Offset(w * 0.42f, h * 0.70f), Size(w * 0.16f, h * 0.14f), style = stroke)
      }
      "check" -> {
        val p = Path().apply {
          moveTo(w * 0.20f, h * 0.50f)
          lineTo(w * 0.42f, h * 0.72f)
          lineTo(w * 0.80f, h * 0.28f)
        }
        drawPath(p, color = tint, style = stroke)
      }
      "eye", "visibility" -> {
        val p = Path().apply {
          moveTo(w * 0.12f, h * 0.50f)
          quadraticTo(w * 0.50f, h * 0.16f, w * 0.88f, h * 0.50f)
          quadraticTo(w * 0.50f, h * 0.84f, w * 0.12f, h * 0.50f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
        drawCircle(tint, radius = w * 0.12f, center = Offset(w * 0.50f, h * 0.50f), style = stroke)
      }
      "eye_off", "visibility_off" -> {
        val p = Path().apply {
          moveTo(w * 0.12f, h * 0.50f)
          quadraticTo(w * 0.50f, h * 0.18f, w * 0.88f, h * 0.50f)
          quadraticTo(w * 0.50f, h * 0.82f, w * 0.12f, h * 0.50f)
        }
        drawPath(p, color = tint, style = stroke)
        drawCircle(tint, radius = w * 0.10f, center = Offset(w * 0.50f, h * 0.50f), style = stroke)
        drawLine(tint, Offset(w * 0.20f, h * 0.20f), Offset(w * 0.80f, h * 0.80f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "lock" -> {
        drawRoundRect(tint, Offset(w * 0.22f, h * 0.44f), Size(w * 0.56f, h * 0.40f), CornerRadius(4f, 4f), stroke)
        drawArc(tint, 180f, 180f, false, Offset(w * 0.32f, h * 0.16f), Size(w * 0.36f, h * 0.54f), style = stroke)
        drawCircle(tint, radius = sw * 0.7f, center = Offset(w * 0.50f, h * 0.64f))
      }
      "key" -> {
        drawCircle(tint, radius = w * 0.18f, center = Offset(w * 0.32f, h * 0.50f), style = stroke)
        drawLine(tint, Offset(w * 0.50f, h * 0.50f), Offset(w * 0.86f, h * 0.50f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.70f, h * 0.50f), Offset(w * 0.70f, h * 0.66f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.84f, h * 0.50f), Offset(w * 0.84f, h * 0.66f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "refresh", "sync" -> {
        drawArc(tint, -40f, 260f, false, Offset(w * 0.18f, h * 0.18f), Size(w * 0.64f, h * 0.64f), style = stroke)
        val arrow = Path().apply {
          moveTo(w * 0.68f, h * 0.16f)
          lineTo(w * 0.84f, h * 0.26f)
          lineTo(w * 0.70f, h * 0.38f)
        }
        drawPath(arrow, color = tint, style = stroke)
      }
      "trash", "delete" -> {
        drawLine(tint, Offset(w * 0.18f, h * 0.28f), Offset(w * 0.82f, h * 0.28f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.38f, h * 0.18f), Offset(w * 0.62f, h * 0.18f), strokeWidth = sw, cap = StrokeCap.Round)
        drawRoundRect(tint, Offset(w * 0.26f, h * 0.28f), Size(w * 0.48f, h * 0.56f), CornerRadius(3f, 3f), stroke)
        drawLine(tint, Offset(w * 0.42f, h * 0.42f), Offset(w * 0.42f, h * 0.70f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.58f, h * 0.42f), Offset(w * 0.58f, h * 0.70f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "edit", "pencil" -> {
        val p = Path().apply {
          moveTo(w * 0.20f, h * 0.80f)
          lineTo(w * 0.24f, h * 0.60f)
          lineTo(w * 0.68f, h * 0.16f)
          lineTo(w * 0.84f, h * 0.32f)
          lineTo(w * 0.40f, h * 0.76f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
      }
      "copy" -> {
        drawRoundRect(tint, Offset(w * 0.32f, h * 0.32f), Size(w * 0.50f, h * 0.54f), CornerRadius(3f, 3f), stroke)
        val p = Path().apply {
          moveTo(w * 0.66f, h * 0.28f)
          lineTo(w * 0.66f, h * 0.16f)
          lineTo(w * 0.18f, h * 0.16f)
          lineTo(w * 0.18f, h * 0.68f)
          lineTo(w * 0.30f, h * 0.68f)
        }
        drawPath(p, color = tint, style = stroke)
      }
      "share" -> {
        drawCircle(tint, radius = w * 0.10f, center = Offset(w * 0.72f, h * 0.24f), style = stroke)
        drawCircle(tint, radius = w * 0.10f, center = Offset(w * 0.26f, h * 0.50f), style = stroke)
        drawCircle(tint, radius = w * 0.10f, center = Offset(w * 0.72f, h * 0.76f), style = stroke)
        drawLine(tint, Offset(w * 0.35f, h * 0.45f), Offset(w * 0.63f, h * 0.29f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.35f, h * 0.55f), Offset(w * 0.63f, h * 0.71f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "book", "manual" -> {
        drawRoundRect(tint, Offset(w * 0.16f, h * 0.18f), Size(w * 0.34f, h * 0.64f), CornerRadius(2f, 2f), stroke)
        drawRoundRect(tint, Offset(w * 0.50f, h * 0.18f), Size(w * 0.34f, h * 0.64f), CornerRadius(2f, 2f), stroke)
      }
      "cpu", "chip", "hardware" -> {
        drawRoundRect(tint, Offset(w * 0.28f, h * 0.28f), Size(w * 0.44f, h * 0.44f), CornerRadius(3f, 3f), stroke)
        for (f in listOf(0.38f, 0.50f, 0.62f)) {
          drawLine(tint, Offset(w * f, h * 0.14f), Offset(w * f, h * 0.28f), strokeWidth = sw, cap = StrokeCap.Round)
          drawLine(tint, Offset(w * f, h * 0.72f), Offset(w * f, h * 0.86f), strokeWidth = sw, cap = StrokeCap.Round)
          drawLine(tint, Offset(w * 0.14f, h * f), Offset(w * 0.28f, h * f), strokeWidth = sw, cap = StrokeCap.Round)
          drawLine(tint, Offset(w * 0.72f, h * f), Offset(w * 0.86f, h * f), strokeWidth = sw, cap = StrokeCap.Round)
        }
      }
      "logs", "list" -> {
        for (y in listOf(0.28f, 0.50f, 0.72f)) {
          drawCircle(tint, radius = sw * 0.65f, center = Offset(w * 0.22f, h * y))
          drawLine(tint, Offset(w * 0.34f, h * y), Offset(w * 0.84f, h * y), strokeWidth = sw, cap = StrokeCap.Round)
        }
      }
      "logout" -> {
        val p = Path().apply {
          moveTo(w * 0.52f, h * 0.18f)
          lineTo(w * 0.20f, h * 0.18f)
          lineTo(w * 0.20f, h * 0.82f)
          lineTo(w * 0.52f, h * 0.82f)
        }
        drawPath(p, color = tint, style = stroke)
        drawLine(tint, Offset(w * 0.44f, h * 0.50f), Offset(w * 0.84f, h * 0.50f), strokeWidth = sw, cap = StrokeCap.Round)
        val arrow = Path().apply {
          moveTo(w * 0.68f, h * 0.34f)
          lineTo(w * 0.84f, h * 0.50f)
          lineTo(w * 0.68f, h * 0.66f)
        }
        drawPath(arrow, color = tint, style = stroke)
      }
      "plus", "add" -> {
        drawLine(tint, Offset(w * 0.50f, h * 0.20f), Offset(w * 0.50f, h * 0.80f), strokeWidth = sw, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.20f, h * 0.50f), Offset(w * 0.80f, h * 0.50f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "settings", "gear" -> {
        drawCircle(tint, radius = w * 0.18f, center = Offset(w * 0.50f, h * 0.50f), style = stroke)
        for (deg in 0 until 360 step 45) {
          val rad = Math.toRadians(deg.toDouble())
          val r1 = w * 0.28f
          val r2 = w * 0.38f
          drawLine(
            tint,
            Offset(w * 0.50f + (r1 * cos(rad)).toFloat(), h * 0.50f + (r1 * sin(rad)).toFloat()),
            Offset(w * 0.50f + (r2 * cos(rad)).toFloat(), h * 0.50f + (r2 * sin(rad)).toFloat()),
            strokeWidth = sw,
            cap = StrokeCap.Round,
          )
        }
      }
      "alert", "warning" -> {
        val p = Path().apply {
          moveTo(w * 0.50f, h * 0.16f)
          lineTo(w * 0.86f, h * 0.82f)
          lineTo(w * 0.14f, h * 0.82f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
        drawLine(tint, Offset(w * 0.50f, h * 0.40f), Offset(w * 0.50f, h * 0.58f), strokeWidth = sw, cap = StrokeCap.Round)
        drawCircle(tint, radius = sw * 0.65f, center = Offset(w * 0.50f, h * 0.70f))
      }
      "wifi" -> {
        drawArc(tint, 225f, 90f, false, Offset(w * 0.12f, h * 0.22f), Size(w * 0.76f, h * 0.76f), style = stroke)
        drawArc(tint, 225f, 90f, false, Offset(w * 0.26f, h * 0.36f), Size(w * 0.48f, h * 0.48f), style = stroke)
        drawCircle(tint, radius = sw * 0.75f, center = Offset(w * 0.50f, h * 0.76f))
      }
      "wifi_off" -> {
        drawArc(tint, 225f, 90f, false, Offset(w * 0.12f, h * 0.22f), Size(w * 0.76f, h * 0.76f), style = stroke)
        drawArc(tint, 225f, 90f, false, Offset(w * 0.26f, h * 0.36f), Size(w * 0.48f, h * 0.48f), style = stroke)
        drawLine(tint, Offset(w * 0.18f, h * 0.20f), Offset(w * 0.82f, h * 0.82f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "play" -> {
        val p = Path().apply {
          moveTo(w * 0.28f, h * 0.20f)
          lineTo(w * 0.78f, h * 0.50f)
          lineTo(w * 0.28f, h * 0.80f)
          close()
        }
        drawPath(p, color = tint, style = stroke)
      }
      "pause" -> {
        drawLine(tint, Offset(w * 0.36f, h * 0.22f), Offset(w * 0.36f, h * 0.78f), strokeWidth = sw * 1.2f, cap = StrokeCap.Round)
        drawLine(tint, Offset(w * 0.64f, h * 0.22f), Offset(w * 0.64f, h * 0.78f), strokeWidth = sw * 1.2f, cap = StrokeCap.Round)
      }
      "thermometer", "temp" -> {
        drawRoundRect(tint, Offset(w * 0.40f, h * 0.14f), Size(w * 0.20f, h * 0.46f), CornerRadius(w * 0.10f, w * 0.10f), stroke)
        drawCircle(tint, radius = w * 0.16f, center = Offset(w * 0.50f, h * 0.72f), style = stroke)
        drawLine(tint, Offset(w * 0.50f, h * 0.36f), Offset(w * 0.50f, h * 0.72f), strokeWidth = sw, cap = StrokeCap.Round)
      }
      "sun" -> {
        drawCircle(tint, radius = w * 0.20f, center = Offset(w * 0.50f, h * 0.50f), style = stroke)
        for (deg in 0 until 360 step 45) {
          val rad = Math.toRadians(deg.toDouble())
          val r1 = w * 0.30f
          val r2 = w * 0.42f
          drawLine(
            tint,
            Offset(w * 0.50f + (r1 * cos(rad)).toFloat(), h * 0.50f + (r1 * sin(rad)).toFloat()),
            Offset(w * 0.50f + (r2 * cos(rad)).toFloat(), h * 0.50f + (r2 * sin(rad)).toFloat()),
            strokeWidth = sw,
            cap = StrokeCap.Round,
          )
        }
      }
      else -> {
        drawCircle(tint, radius = w * 0.26f, center = Offset(w * 0.50f, h * 0.42f), style = stroke)
        drawLine(tint, Offset(w * 0.38f, h * 0.78f), Offset(w * 0.62f, h * 0.78f), strokeWidth = sw, cap = StrokeCap.Round)
      }
    }
  }
}
