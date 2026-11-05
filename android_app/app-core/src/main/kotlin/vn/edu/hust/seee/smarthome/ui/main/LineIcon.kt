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
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * Custom Canvas Vector Icons — Feather-like line icons for every device and tab (`P2-03`).
 */
@Composable
fun LineIcon(name: String, tint: Color, size: Int = 18, strokeWidth: Dp = 1.75.dp) {
  LineIcon(name = name, tint = tint, size = size.dp, strokeWidth = strokeWidth)
}

@Composable
fun LineIcon(name: String, tint: Color, size: Dp, strokeWidth: Dp = 1.75.dp) {
  Canvas(modifier = Modifier.size(size)) {
    val w = this.size.width
    val h = this.size.height
    val stroke = Stroke(width = strokeWidth.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
    val sx = w / 24f
    val sy = h / 24f

    when (name) {
      "home" -> {
        val path = Path().apply {
          moveTo(3f * sx, 10.5f * sy)
          lineTo(12f * sx, 3f * sy)
          lineTo(21f * sx, 10.5f * sy)
          lineTo(21f * sx, 20f * sy)
          lineTo(15f * sx, 20f * sy)
          lineTo(15f * sx, 14f * sy)
          lineTo(9f * sx, 14f * sy)
          lineTo(9f * sx, 20f * sy)
          lineTo(3f * sx, 20f * sy)
          close()
        }
        drawPath(path, color = tint, style = stroke)
      }
      "grid" -> {
        drawRoundRect(tint, Offset(3f * sx, 3f * sy), Size(7f * sx, 7f * sy), CornerRadius(1.5f * sx), stroke)
        drawRoundRect(tint, Offset(14f * sx, 3f * sy), Size(7f * sx, 7f * sy), CornerRadius(1.5f * sx), stroke)
        drawRoundRect(tint, Offset(3f * sx, 14f * sy), Size(7f * sx, 7f * sy), CornerRadius(1.5f * sx), stroke)
        drawRoundRect(tint, Offset(14f * sx, 14f * sy), Size(7f * sx, 7f * sy), CornerRadius(1.5f * sx), stroke)
      }
      "mic" -> {
        drawRoundRect(tint, Offset(9f * sx, 3f * sy), Size(6f * sx, 11f * sy), CornerRadius(3f * sx), stroke)
        val arcPath = Path().apply {
          moveTo(5f * sx, 11f * sy)
          cubicTo(5f * sx, 15.5f * sy, 8f * sx, 18f * sy, 12f * sx, 18f * sy)
          cubicTo(16f * sx, 18f * sy, 19f * sx, 15.5f * sy, 19f * sx, 11f * sy)
        }
        drawPath(arcPath, color = tint, style = stroke)
        drawLine(tint, Offset(12f * sx, 18f * sy), Offset(12f * sx, 21f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(8f * sx, 21f * sy), Offset(16f * sx, 21f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "user" -> {
        drawCircle(tint, radius = 4f * sx, center = Offset(12f * sx, 8f * sy), style = stroke)
        val bodyPath = Path().apply {
          moveTo(4f * sx, 20f * sy)
          cubicTo(4f * sx, 15.5f * sy, 7.5f * sx, 14f * sy, 12f * sx, 14f * sy)
          cubicTo(16.5f * sx, 14f * sy, 20f * sx, 15.5f * sy, 20f * sx, 20f * sy)
        }
        drawPath(bodyPath, color = tint, style = stroke)
      }
      "lamp" -> {
        // Lightbulb shape (`P2-03`)
        drawCircle(tint, radius = 5.5f * sx, center = Offset(12f * sx, 9f * sy), style = stroke)
        drawLine(tint, Offset(9.5f * sx, 15.5f * sy), Offset(14.5f * sx, 15.5f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(10f * sx, 18.5f * sy), Offset(14f * sx, 18.5f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(11f * sx, 21f * sy), Offset(13f * sx, 21f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "ac" -> {
        // Air conditioner unit with airflow waves
        drawRoundRect(tint, Offset(3f * sx, 4f * sy), Size(18f * sx, 9f * sy), CornerRadius(2f * sx), stroke)
        drawLine(tint, Offset(6f * sx, 10f * sy), Offset(18f * sx, 10f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(7f * sx, 16f * sy), Offset(6f * sx, 20f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(12f * sx, 16f * sy), Offset(12f * sx, 20f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(17f * sx, 16f * sy), Offset(18f * sx, 20f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "fan" -> {
        // Fan blades + center hub
        drawCircle(tint, radius = 2.2f * sx, center = Offset(12f * sx, 12f * sy), style = stroke)
        drawCircle(tint, radius = 3.2f * sx, center = Offset(12f * sx, 6f * sy), style = stroke)
        drawCircle(tint, radius = 3.2f * sx, center = Offset(12f * sx, 18f * sy), style = stroke)
        drawCircle(tint, radius = 3.2f * sx, center = Offset(6f * sx, 12f * sy), style = stroke)
        drawCircle(tint, radius = 3.2f * sx, center = Offset(18f * sx, 12f * sy), style = stroke)
      }
      "lock" -> {
        // Padlock shape (`P2-03`)
        drawRoundRect(tint, Offset(5f * sx, 11f * sy), Size(14f * sx, 10f * sy), CornerRadius(2f * sx), stroke)
        val shackle = Path().apply {
          moveTo(8f * sx, 11f * sy)
          lineTo(8f * sx, 7f * sy)
          cubicTo(8f * sx, 4.5f * sy, 16f * sx, 4.5f * sy, 16f * sx, 7f * sy)
          lineTo(16f * sx, 11f * sy)
        }
        drawPath(shackle, color = tint, style = stroke)
        drawCircle(tint, radius = 1.3f * sx, center = Offset(12f * sx, 16f * sy))
      }
      "alarm" -> {
        // Siren / bell shape (`P2-03`)
        val bell = Path().apply {
          moveTo(6f * sx, 17f * sy)
          lineTo(7.5f * sx, 10f * sy)
          cubicTo(8f * sx, 6.5f * sy, 16f * sx, 6.5f * sy, 16.5f * sx, 10f * sy)
          lineTo(18f * sx, 17f * sy)
          close()
        }
        drawPath(bell, color = tint, style = stroke)
        drawLine(tint, Offset(4f * sx, 17f * sy), Offset(20f * sx, 17f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(12f * sx, 3f * sy), Offset(12f * sx, 5f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(5f * sx, 5f * sy), Offset(6.5f * sx, 6.5f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(19f * sx, 5f * sy), Offset(17.5f * sx, 6.5f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "pump" -> {
        // Water droplet / garden pump shape (`P2-03`)
        val drop = Path().apply {
          moveTo(12f * sx, 3.5f * sy)
          cubicTo(12f * sx, 3.5f * sy, 6f * sx, 11f * sy, 6f * sx, 15f * sy)
          cubicTo(6f * sx, 18.5f * sy, 8.7f * sx, 21f * sy, 12f * sx, 21f * sy)
          cubicTo(15.3f * sx, 21f * sy, 18f * sx, 18.5f * sy, 18f * sx, 15f * sy)
          cubicTo(18f * sx, 11f * sy, 12f * sx, 3.5f * sy, 12f * sx, 3.5f * sy)
          close()
        }
        drawPath(drop, color = tint, style = stroke)
      }
      "qr" -> {
        drawRoundRect(tint, Offset(3f * sx, 3f * sy), Size(7f * sx, 7f * sy), CornerRadius(1f * sx), stroke)
        drawRoundRect(tint, Offset(14f * sx, 3f * sy), Size(7f * sx, 7f * sy), CornerRadius(1f * sx), stroke)
        drawRoundRect(tint, Offset(3f * sx, 14f * sy), Size(7f * sx, 7f * sy), CornerRadius(1f * sx), stroke)
        drawLine(tint, Offset(14f * sx, 14f * sy), Offset(14f * sx, 21f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(18f * sx, 14f * sy), Offset(21f * sx, 14f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(18f * sx, 18f * sy), Offset(21f * sx, 21f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "clock" -> {
        drawCircle(tint, radius = 9f * sx, center = Offset(12f * sx, 12f * sy), style = stroke)
        drawLine(tint, Offset(12f * sx, 7f * sy), Offset(12f * sx, 12f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(12f * sx, 12f * sy), Offset(15.5f * sx, 14f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "plus" -> {
        drawLine(tint, Offset(12f * sx, 5f * sy), Offset(12f * sx, 19f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(5f * sx, 12f * sy), Offset(19f * sx, 12f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "check" -> {
        val path = Path().apply {
          moveTo(5f * sx, 12.5f * sy)
          lineTo(10f * sx, 17.5f * sy)
          lineTo(19f * sx, 6.5f * sy)
        }
        drawPath(path, color = tint, style = stroke)
      }
      "x" -> {
        drawLine(tint, Offset(6f * sx, 6f * sy), Offset(18f * sx, 18f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(18f * sx, 6f * sy), Offset(6f * sx, 18f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      "back" -> {
        drawLine(tint, Offset(19f * sx, 12f * sy), Offset(5f * sx, 12f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(11f * sx, 6f * sy), Offset(5f * sx, 12f * sy), strokeWidth.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(11f * sx, 18f * sy), Offset(5f * sx, 12f * sy), strokeWidth.toPx(), StrokeCap.Round)
      }
      else -> {
        drawCircle(tint, radius = 8f * sx, center = Offset(12f * sx, 12f * sy), style = stroke)
      }
    }
  }
}
