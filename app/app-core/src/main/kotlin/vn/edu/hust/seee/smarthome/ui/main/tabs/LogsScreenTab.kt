package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.models.AuditLogEntry
import vn.edu.hust.seee.smarthome.ui.main.models.KnowledgeBaseEntry
import vn.edu.hust.seee.smarthome.ui.main.models.VoiceLatencyTelemetry

@Composable
fun LogsScreenTab(
  selectedTier: Int,
  auditLogs: List<AuditLogEntry>,
  knowledgeBaseItems: List<KnowledgeBaseEntry>,
  logsLoading: Boolean,
  logsErrorMessage: String,
  logsCategoryFilter: String,
  onLogsCategoryFilterChange: (String) -> Unit,
  logsSearchQuery: String,
  onLogsSearchQueryChange: (String) -> Unit,
  onRefreshLogsDashboard: () -> Unit,
  onAddKnowledgeEntry: (topic: String, keywords: String, content: String, minTier: Int) -> Unit,
  voiceTelemetry: VoiceLatencyTelemetry,
  lastSyncTime: String,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  modifier: Modifier = Modifier,
) {
  var activeSection by remember { mutableIntStateOf(0) } // 0 = Nhật ký, 1 = Tri thức (KB) & Đo lường
  var showKbForm by remember { mutableStateOf(false) }
  var kbTopic by remember { mutableStateOf("") }
  var kbKeywords by remember { mutableStateOf("") }
  var kbContent by remember { mutableStateOf("") }
  var kbMinTier by remember { mutableIntStateOf(3) }
  var kbFormMessage by remember { mutableStateOf("") }

  LaunchedEffect(Unit) {
    onRefreshLogsDashboard()
  }

  Column(
    modifier = modifier.fillMaxWidth().padding(bottom = 16.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp),
  ) {
    if (selectedTier == 1) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        TierChip(
          label = "Nhật ký (${auditLogs.size})",
          selected = activeSection == 0,
          activeColor = accentCyan,
          onClick = { activeSection = 0 },
          modifier = Modifier.weight(1f),
        )
        TierChip(
          label = "Tri thức (KB) & Đo lường",
          selected = activeSection == 1,
          activeColor = accentCyan,
          onClick = { activeSection = 1 },
          modifier = Modifier.weight(1f),
        )
      }
    }

    if (selectedTier != 1 || activeSection == 0) {
    // 1. Search & Audit Logs Card
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(14.dp),
      verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = "Nhật ký hệ thống (SQLite)",
          color = textPrimary,
          fontSize = 15.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Box(
          modifier = Modifier
            .heightIn(min = 36.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(Color(0xFFE6F3F2))
            .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
            .clickable(enabled = !logsLoading) { onRefreshLogsDashboard() }
            .padding(horizontal = 12.dp, vertical = 6.dp),
          contentAlignment = Alignment.Center,
        ) {
          Text(
            text = if (logsLoading) "Đang tải..." else "Làm mới",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
      ) {
        OutlinedTextField(
          value = logsSearchQuery,
          onValueChange = onLogsSearchQueryChange,
          placeholder = { Text("Tìm theo sự kiện, người dùng...", fontSize = 12.sp, maxLines = 1) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.weight(1f),
        )
        Button(
          onClick = onRefreshLogsDashboard,
          enabled = !logsLoading,
          colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
          shape = RoundedCornerShape(10.dp),
          contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
          modifier = Modifier.heightIn(min = 48.dp),
        ) {
          Text("Lọc", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }
      }

      Row(
        modifier = Modifier
          .fillMaxWidth()
          .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        listOf(
          "" to "Tất cả",
          "AUTH" to "Bảo mật",
          "DEVICE" to "Thiết bị",
          "VOICE" to "Giọng nói",
          "AUTOMATION" to "Tự động",
          "SYSTEM" to "Hệ thống",
        ).forEach { (catCode, catLabel) ->
          TierChip(
            label = catLabel,
            selected = logsCategoryFilter.equals(catCode, ignoreCase = true),
            activeColor = accentCyan,
            onClick = {
              onLogsCategoryFilterChange(catCode)
              onRefreshLogsDashboard()
            },
          )
        }
      }

      if (logsErrorMessage.isNotBlank()) {
        Text(
          text = logsErrorMessage,
          color = accentRed,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
        )
      }

      if (auditLogs.isEmpty()) {
        Text(
          text = if (logsLoading) "Đang tải nhật ký từ máy chủ..." else "Chưa có bản ghi nhật ký phù hợp.",
          color = textSecondary,
          fontSize = 13.sp,
        )
      } else {
        auditLogs.take(40).forEach { entry ->
          val labelLow = entry.resultLabel.lowercase()
          val lvlLow = entry.level.lowercase()
          val isFail = labelLow.contains("thất bại") || labelLow.contains("lỗi") || labelLow.contains("chặn") || lvlLow == "error"
          val isWarn = !isFail && (labelLow.contains("cảnh báo") || labelLow.contains("kiểm tra") || lvlLow == "warn" || lvlLow == "warning")
          val badgeColor = when {
            isFail -> accentRed
            isWarn -> Color(0xFF9D6825)
            else -> accentCyan
          }
          val badgeBg = when {
            isFail -> Color(0xFFFDF2F2)
            isWarn -> Color(0xFFF6EFE4)
            else -> Color(0xFFE6F3F2)
          }

          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(10.dp))
              .background(bgDark)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
              .padding(horizontal = 12.dp, vertical = 9.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
          ) {
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              Text(
                text = entry.event,
                color = textPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 3,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f).padding(end = 8.dp),
              )
              Text(
                text = entry.resultLabel,
                color = badgeColor,
                fontSize = 11.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                modifier = Modifier
                  .clip(RoundedCornerShape(999.dp))
                  .background(badgeBg)
                  .padding(horizontal = 8.dp, vertical = 2.dp),
              )
            }
            if (entry.detail.isNotBlank() && entry.detail.trim() != entry.event.trim()) {
              Text(
                text = entry.detail,
                color = textSecondary,
                fontSize = 12.sp,
                maxLines = 3,
                overflow = TextOverflow.Ellipsis,
              )
            }
            Text(
              text = "${entry.time.ifBlank { "--" }} · ${entry.actor.ifBlank { "Hệ thống" }} · ${entry.category}",
              color = textSecondary,
              fontSize = 11.sp,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
          }
        }
      }
    }
    }

    // 2. Đo lường hiệu năng giọng nói thực tế & Knowledge Base (Chỉ Chủ nhà Tier 1)
    if (selectedTier == 1 && activeSection == 1) {
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Text(
          text = "Thông số đo lường thực tế",
          color = textPrimary,
          fontSize = 14.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = "Kênh giọng nói: ${voiceTelemetry.transport.ifBlank { "--" }} · Nguồn âm thanh: ${voiceTelemetry.audioSource.ifBlank { "--" }}",
          color = textSecondary,
          fontSize = 12.sp,
        )
        Text(
          text = "Độ trễ xử lý: ${voiceTelemetry.sttOrTurnMs?.let { "$it ms" } ?: "--"} · TTFA Aoede: ${voiceTelemetry.ttfaMs?.let { "$it ms" } ?: "--"}",
          color = textSecondary,
          fontSize = 12.sp,
        )
        Text(
          text = "RMS micro gần nhất: ${(voiceTelemetry.rmsLevel.coerceIn(0f, 1f) * 100f).roundToInt()}% · Echo Guard: ${if (voiceTelemetry.echoGuardActive) "Đang kích hoạt" else "Chờ"} · Barge-in: ${voiceTelemetry.bargeInCount}",
          color = textSecondary,
          fontSize = 12.sp,
        )
        Text(
          text = "Đồng bộ gần nhất: ${lastSyncTime.ifBlank { "--" }}",
          color = textSecondary,
          fontSize = 11.sp,
        )
      }

      // 3. Knowledge Base (RAG)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Tri thức nhà thông minh (KB)",
            color = textPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Box(
            modifier = Modifier
              .heightIn(min = 36.dp)
              .clip(RoundedCornerShape(8.dp))
              .background(Color(0xFFE6F3F2))
              .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
              .clickable { showKbForm = !showKbForm }
              .padding(horizontal = 10.dp, vertical = 6.dp),
            contentAlignment = Alignment.Center,
          ) {
            Text(
              text = if (showKbForm) "Ẩn biểu mẫu" else "+ Thêm tri thức",
              color = accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }

        if (showKbForm) {
          OutlinedTextField(
            value = kbTopic,
            onValueChange = { kbTopic = it; kbFormMessage = "" },
            label = { Text("Chủ đề (topic)", fontSize = 12.sp) },
            placeholder = { Text("VD: Quy tắc tưới cây", fontSize = 12.sp) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
          )
          OutlinedTextField(
            value = kbKeywords,
            onValueChange = { kbKeywords = it; kbFormMessage = "" },
            label = { Text("Từ khóa tìm kiếm", fontSize = 12.sp) },
            placeholder = { Text("VD: tưới cây, bơm, sân vườn", fontSize = 12.sp) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
          )
          OutlinedTextField(
            value = kbContent,
            onValueChange = { kbContent = it; kbFormMessage = "" },
            label = { Text("Nội dung tri thức", fontSize = 12.sp) },
            placeholder = { Text("Nhập hướng dẫn hoặc thông tin trợ lý cần nhớ...", fontSize = 12.sp) },
            minLines = 2,
            maxLines = 4,
            modifier = Modifier.fillMaxWidth(),
          )
          Text("Phạm vi truy cập tối thiểu:", color = textSecondary, fontSize = 12.sp)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            listOf(1 to "Chủ nhà", 2 to "Gia đình", 3 to "Khách").forEach { (tier, lbl) ->
              TierChip(
                label = lbl,
                selected = kbMinTier == tier,
                activeColor = accentCyan,
                onClick = { kbMinTier = tier },
                modifier = Modifier.weight(1f),
              )
            }
          }
          if (kbFormMessage.isNotBlank()) {
            Text(kbFormMessage, color = accentRed, fontSize = 12.sp)
          }
          Button(
            onClick = {
              if (kbTopic.isBlank() || kbContent.isBlank()) {
                kbFormMessage = "Vui lòng nhập chủ đề và nội dung tri thức."
              } else {
                onAddKnowledgeEntry(kbTopic.trim(), kbKeywords.trim(), kbContent.trim(), kbMinTier)
                kbTopic = ""
                kbKeywords = ""
                kbContent = ""
                kbFormMessage = ""
                showKbForm = false
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
          ) {
            Text("Lưu vào Knowledge Base", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }

        if (knowledgeBaseItems.isEmpty()) {
          Text(
            text = "Chưa có mục tri thức nào được tải.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          knowledgeBaseItems.take(20).forEach { kb ->
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(10.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(3.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
              ) {
                Text(
                  text = kb.topic,
                  color = textPrimary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.SemiBold,
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                )
                Text(
                  text = "Tầng <= ${kb.minTier}",
                  color = accentCyan,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
              Text(text = kb.content, color = textPrimary, fontSize = 12.sp)
              if (kb.keywords.isNotBlank()) {
                Text(text = "Từ khóa: ${kb.keywords}", color = textSecondary, fontSize = 11.sp)
              }
            }
          }
        }
      }
    }
  }
}
