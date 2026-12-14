package vn.edu.hust.seee.smarthome.ui.main.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import vn.edu.hust.seee.smarthome.ui.main.models.extractInviteToken as extractInviteTokenModel

fun extractInviteToken(raw: String): String = extractInviteTokenModel(raw)

data class QrSvgRect(
  val x: Float,
  val y: Float,
  val width: Float,
  val height: Float,
)

sealed interface QrSvgPathOp {
  data class MoveTo(val x: Float, val y: Float) : QrSvgPathOp
  data class LineTo(val x: Float, val y: Float) : QrSvgPathOp
  object Close : QrSvgPathOp
}

data class ParsedQrSvg(
  val minX: Float = 0f,
  val minY: Float = 0f,
  val viewBoxWidth: Float = 0f,
  val viewBoxHeight: Float = 0f,
  val rects: List<QrSvgRect> = emptyList(),
  val pathOps: List<QrSvgPathOp> = emptyList(),
) {
  val isValid: Boolean
    get() = viewBoxWidth > 0f && viewBoxHeight > 0f && (rects.isNotEmpty() || pathOps.isNotEmpty())
}

private val SVG_TAG_RE = Regex("<svg\\b([^>]*)>", RegexOption.IGNORE_CASE)
private val RECT_TAG_RE = Regex("<rect\\b([^>]*)/?>", RegexOption.IGNORE_CASE)
private val PATH_TAG_RE = Regex("<path\\b([^>]*)/?>", RegexOption.IGNORE_CASE)
private val ATTR_RE = Regex("""([a-zA-Z_:][\w:.\-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
private val PATH_TOKEN_RE = Regex("""[MmLlHhVvZz]|[+\-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+\-]?\d+)?""")

fun parseQrSvg(svg: String): ParsedQrSvg {
  val raw = svg.trim()
  if (raw.isEmpty()) return ParsedQrSvg()

  var minX = 0f
  var minY = 0f
  var vbWidth = 0f
  var vbHeight = 0f

  val svgMatch = SVG_TAG_RE.find(raw)
  if (svgMatch != null) {
    val attrs = parseAttributes(svgMatch.groupValues[1])
    val vb = attrs["viewbox"]?.trim().orEmpty()
    if (vb.isNotEmpty()) {
      val nums = vb.split(Regex("[\\s,]+")).mapNotNull { it.toFloatOrNull() }
      if (nums.size >= 4) {
        minX = nums[0]
        minY = nums[1]
        vbWidth = nums[2]
        vbHeight = nums[3]
      }
    }
    if (vbWidth <= 0f) vbWidth = parseNumericAttr(attrs["width"])
    if (vbHeight <= 0f) vbHeight = parseNumericAttr(attrs["height"])
  }

  val rects = ArrayList<QrSvgRect>()
  for (m in RECT_TAG_RE.findAll(raw)) {
    val attrs = parseAttributes(m.groupValues[1])
    val fill = attrs["fill"]?.trim()?.lowercase(Locale.ROOT).orEmpty()
    if (isLightOrTransparentFill(fill)) continue
    val x = parseNumericAttr(attrs["x"], 0f)
    val y = parseNumericAttr(attrs["y"], 0f)
    val w = parseNumericAttr(attrs["width"], 0f)
    val h = parseNumericAttr(attrs["height"], 0f)
    if (w > 0f && h > 0f) {
      rects.add(QrSvgRect(x = x, y = y, width = w, height = h))
    }
  }

  val pathOps = ArrayList<QrSvgPathOp>()
  for (m in PATH_TAG_RE.findAll(raw)) {
    val attrs = parseAttributes(m.groupValues[1])
    val fill = attrs["fill"]?.trim()?.lowercase(Locale.ROOT).orEmpty()
    if (isLightOrTransparentFill(fill)) continue
    val d = attrs["d"].orEmpty()
    if (d.isNotBlank()) {
      parseSvgPathData(d, pathOps)
    }
  }

  if (vbWidth <= 0f || vbHeight <= 0f) {
    val maxRectX = rects.maxOfOrNull { it.x + it.width } ?: 0f
    val maxRectY = rects.maxOfOrNull { it.y + it.height } ?: 0f
    val maxPathX = pathOps.maxOfOrNull {
      when (it) {
        is QrSvgPathOp.MoveTo -> it.x
        is QrSvgPathOp.LineTo -> it.x
        QrSvgPathOp.Close -> 0f
      }
    } ?: 0f
    val maxPathY = pathOps.maxOfOrNull {
      when (it) {
        is QrSvgPathOp.MoveTo -> it.y
        is QrSvgPathOp.LineTo -> it.y
        QrSvgPathOp.Close -> 0f
      }
    } ?: 0f
    if (vbWidth <= 0f) vbWidth = maxOf(maxRectX, maxPathX)
    if (vbHeight <= 0f) vbHeight = maxOf(maxRectY, maxPathY)
  }

  return ParsedQrSvg(
    minX = minX,
    minY = minY,
    viewBoxWidth = vbWidth,
    viewBoxHeight = vbHeight,
    rects = rects,
    pathOps = pathOps,
  )
}

private fun parseAttributes(rawAttrs: String): Map<String, String> {
  val map = LinkedHashMap<String, String>()
  for (m in ATTR_RE.findAll(rawAttrs)) {
    val key = m.groupValues[1].lowercase(Locale.ROOT)
    val value = m.groupValues[2].ifEmpty { m.groupValues[3] }
    map[key] = value
  }
  return map
}

private fun parseNumericAttr(raw: String?, fallback: Float = 0f): Float {
  if (raw.isNullOrBlank()) return fallback
  val cleaned = raw.trim().replace(Regex("[a-zA-Z%]+$"), "")
  return cleaned.toFloatOrNull() ?: fallback
}

private fun isLightOrTransparentFill(fill: String): Boolean {
  if (fill.isEmpty()) return false
  return fill == "none" ||
    fill == "transparent" ||
    fill == "white" ||
    fill == "#fff" ||
    fill == "#ffffff" ||
    fill == "rgb(255,255,255)" ||
    fill == "rgb(255, 255, 255)"
}

private fun parseSvgPathData(d: String, out: MutableList<QrSvgPathOp>) {
  val tokens = PATH_TOKEN_RE.findAll(d).map { it.value }.toList()
  var idx = 0
  var curX = 0f
  var curY = 0f
  var startX = 0f
  var startY = 0f
  var cmd = '\u0000'

  fun isCommand(tok: String): Boolean = tok.length == 1 && tok[0].isLetter()
  fun nextFloat(): Float? {
    if (idx >= tokens.size || isCommand(tokens[idx])) return null
    return tokens[idx++].toFloatOrNull()
  }

  while (idx < tokens.size) {
    val tok = tokens[idx]
    if (isCommand(tok)) {
      cmd = tok[0]
      idx++
      if (cmd == 'Z' || cmd == 'z') {
        out.add(QrSvgPathOp.Close)
        curX = startX
        curY = startY
        continue
      }
    } else if (cmd == '\u0000') {
      idx++
      continue
    }

    when (cmd) {
      'M' -> {
        val x = nextFloat() ?: continue
        val y = nextFloat() ?: continue
        curX = x
        curY = y
        startX = x
        startY = y
        out.add(QrSvgPathOp.MoveTo(curX, curY))
        cmd = 'L'
      }
      'm' -> {
        val dx = nextFloat() ?: continue
        val dy = nextFloat() ?: continue
        curX += dx
        curY += dy
        startX = curX
        startY = curY
        out.add(QrSvgPathOp.MoveTo(curX, curY))
        cmd = 'l'
      }
      'L' -> {
        val x = nextFloat() ?: continue
        val y = nextFloat() ?: continue
        curX = x
        curY = y
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      'l' -> {
        val dx = nextFloat() ?: continue
        val dy = nextFloat() ?: continue
        curX += dx
        curY += dy
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      'H' -> {
        val x = nextFloat() ?: continue
        curX = x
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      'h' -> {
        val dx = nextFloat() ?: continue
        curX += dx
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      'V' -> {
        val y = nextFloat() ?: continue
        curY = y
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      'v' -> {
        val dy = nextFloat() ?: continue
        curY += dy
        out.add(QrSvgPathOp.LineTo(curX, curY))
      }
      else -> {
        idx++
      }
    }
  }
}

@Composable
fun QrCodeView(
  qrSvg: String,
  modifier: Modifier = Modifier,
  size: Dp = 200.dp,
  foregroundColor: Color = Color(0xFF111111),
  backgroundColor: Color = Color.White,
  borderColor: Color = Color(0xFFE5EBEC),
) {
  val parsed = remember(qrSvg) { parseQrSvg(qrSvg) }

  Box(
    modifier = modifier
      .size(size)
      .clip(RoundedCornerShape(14.dp))
      .background(backgroundColor)
      .border(1.dp, borderColor, RoundedCornerShape(14.dp))
      .padding(12.dp),
    contentAlignment = Alignment.Center,
  ) {
    if (!parsed.isValid) {
      Text(
        text = "Chưa có mã QR",
        color = Color(0xFF687A80),
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )
    } else {
      Canvas(modifier = Modifier.fillMaxSize()) {
        val drawScale = minOf(
          this.size.width / parsed.viewBoxWidth,
          this.size.height / parsed.viewBoxHeight,
        )
        val offsetX = (this.size.width - parsed.viewBoxWidth * drawScale) / 2f - parsed.minX * drawScale
        val offsetY = (this.size.height - parsed.viewBoxHeight * drawScale) / 2f - parsed.minY * drawScale

        for (rect in parsed.rects) {
          drawRect(
            color = foregroundColor,
            topLeft = Offset(
              x = offsetX + rect.x * drawScale,
              y = offsetY + rect.y * drawScale,
            ),
            size = Size(
              width = rect.width * drawScale,
              height = rect.height * drawScale,
            ),
          )
        }

        if (parsed.pathOps.isNotEmpty()) {
          val composePath = Path().apply {
            fillType = PathFillType.EvenOdd
            for (op in parsed.pathOps) {
              when (op) {
                is QrSvgPathOp.MoveTo -> moveTo(offsetX + op.x * drawScale, offsetY + op.y * drawScale)
                is QrSvgPathOp.LineTo -> lineTo(offsetX + op.x * drawScale, offsetY + op.y * drawScale)
                QrSvgPathOp.Close -> close()
              }
            }
          }
          drawPath(path = composePath, color = foregroundColor)
        }
      }
    }
  }
}
