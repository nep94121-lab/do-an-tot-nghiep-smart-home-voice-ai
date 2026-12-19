package vn.edu.hust.seee.smarthome.ui.main.components

import android.graphics.Bitmap
import android.graphics.Color as AndroidColor
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.models.AwayPolicyConfig
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.PendingAutomationConfirmation

@Composable
fun AccountMenuRow(
  title: String,
  subtitle: String,
  textPrimary: Color,
  textSecondary: Color,
  cardBorder: Color,
  onClick: () -> Unit,
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .heightIn(min = 48.dp)
      .clip(RoundedCornerShape(12.dp))
      .background(Color(0xFFF5F7F7))
      .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
      .clickable { onClick() }
      .padding(horizontal = 14.dp, vertical = 12.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
      Text(
        text = title,
        color = textPrimary,
        fontSize = 14.sp,
        fontWeight = FontWeight.Medium,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
      )
      Text(
        text = subtitle,
        color = textSecondary,
        fontSize = 12.sp,
        fontWeight = FontWeight.Normal,
        maxLines = 2,
        overflow = TextOverflow.Ellipsis,
      )
    }
    LineIcon("chevron_right", textSecondary, 16)
  }
}

@Composable
fun DeviceRowCard(
  dev: HardwareDevice,
  isOn: Boolean,
  accentCyan: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onToggle: (Boolean) -> Unit,
  boardOnline: Boolean = true,
  awayLocked: Boolean = false,
  lastSeenVi: String = "",
  onOfflineTap: () -> Unit = {},
) {
  val offlineRed = Color(0xFFC83E3B)
  val offlineBg = Color(0xFFFEF5F5)
  val offlineBorder = Color(0xFFEBC8C7)
  val awayAmber = Color(0xFF9D6825)
  val awayBg = Color(0xFFF6EFE4)
  val awayBorder = Color(0xFFE0C8A4)
  val isBlocked = !boardOnline || awayLocked
  val rowBg = when {
    !boardOnline -> offlineBg
    awayLocked -> awayBg
    isOn -> Color(0xFFF8FCFC)
    else -> Color(0xFFF5F7F7)
  }
  val rowBorder = when {
    !boardOnline -> offlineBorder
    awayLocked -> awayBorder
    isOn -> Color(0xFFB9DEDB)
    else -> cardBorder
  }
  val metaLine = buildString {
    append(dev.pinInfo)
    if (dev.gpioLabel.isNotBlank()) {
      append(" · ")
      append(dev.gpioLabel)
    }
    append(" · ")
    append(if (isOn) dev.onLabel else dev.offLabel)
  }

  Row(
    modifier = Modifier
      .fillMaxWidth()
      .heightIn(min = 54.dp)
      .clip(RoundedCornerShape(12.dp))
      .background(rowBg)
      .border(1.dp, rowBorder, RoundedCornerShape(12.dp))
      .then(if (isBlocked) Modifier.clickable { onOfflineTap() } else Modifier)
      .padding(horizontal = 10.dp, vertical = 7.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f).padding(end = 8.dp)) {
      Box(
        modifier = Modifier
          .size(34.dp)
          .clip(RoundedCornerShape(8.dp))
          .background(Color.White)
          .border(1.dp, rowBorder, RoundedCornerShape(8.dp)),
        contentAlignment = Alignment.Center,
      ) {
        LineIcon(
          dev.icon,
          when {
            !boardOnline -> offlineRed
            awayLocked -> awayAmber
            else -> accentCyan
          },
          16,
        )
      }
      Spacer(modifier = Modifier.width(8.dp))
      Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Text(
            text = dev.name,
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false),
          )
          if (!boardOnline) {
            Text(
              text = "Mất kết nối",
              color = offlineRed,
              fontSize = 10.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(Color(0xFFFDECEC))
                .border(1.dp, offlineBorder, RoundedCornerShape(999.dp))
                .padding(horizontal = 6.dp, vertical = 1.dp),
            )
          } else if (awayLocked) {
            Text(
              text = "Tạm khóa",
              color = awayAmber,
              fontSize = 10.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(Color(0xFFFCF7EE))
                .border(1.dp, awayBorder, RoundedCornerShape(999.dp))
                .padding(horizontal = 6.dp, vertical = 1.dp),
            )
          }
        }
        Text(
          text = metaLine,
          color = textSecondary,
          fontSize = 11.sp,
          fontWeight = FontWeight.Normal,
          maxLines = 2,
          overflow = TextOverflow.Ellipsis,
        )
        if (!boardOnline) {
          Text(
            text = "Lần cuối: ${lastSeenVi.ifBlank { "--" }}",
            color = offlineRed,
            fontSize = 10.sp,
            fontWeight = FontWeight.Normal,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
        } else if (awayLocked) {
          Text(
            text = "Đang khóa khi Vắng nhà",
            color = awayAmber,
            fontSize = 10.sp,
            fontWeight = FontWeight.Normal,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
        }
      }
    }

    Box(
      modifier = if (isBlocked) Modifier.clickable { onOfflineTap() } else Modifier,
      contentAlignment = Alignment.Center,
    ) {
      Switch(
        checked = isOn,
        onCheckedChange = { newVal ->
          if (!isBlocked) onToggle(newVal) else onOfflineTap()
        },
        enabled = !isBlocked,
        modifier = Modifier.heightIn(min = 38.dp),
        colors = SwitchDefaults.colors(
          checkedThumbColor = Color.White,
          checkedTrackColor = accentCyan,
          uncheckedThumbColor = textSecondary,
          uncheckedTrackColor = cardBorder,
          disabledCheckedThumbColor = Color.White.copy(alpha = 0.7f),
          disabledCheckedTrackColor = accentCyan.copy(alpha = 0.35f),
          disabledUncheckedThumbColor = textSecondary.copy(alpha = 0.55f),
          disabledUncheckedTrackColor = cardBorder.copy(alpha = 0.6f),
        ),
      )
    }
  }
}

@Composable
fun BottomTabItem(
  label: String,
  iconKind: String,
  selected: Boolean,
  activeColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
) {
  Column(
    modifier = modifier
      .heightIn(min = 48.dp)
      .clip(RoundedCornerShape(12.dp))
      .background(if (selected) Color(0xFFE6F3F2) else Color.Transparent)
      .clickable { onClick() }
      .padding(vertical = 6.dp, horizontal = 4.dp),
    horizontalAlignment = Alignment.CenterHorizontally,
    verticalArrangement = Arrangement.spacedBy(3.dp),
  ) {
    LineIcon(
      kind = iconKind,
      tint = if (selected) activeColor else Color(0xFF687A80),
      sizeDp = 20,
    )
    Text(
      text = label,
      color = if (selected) activeColor else Color(0xFF687A80),
      fontSize = 11.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
    )
  }
}

@Composable
fun TierChip(
  label: String,
  selected: Boolean,
  activeColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
) {
  Box(
    modifier = modifier
      .heightIn(min = 38.dp)
      .clip(RoundedCornerShape(10.dp))
      .background(if (selected) Color(0xFFE6F3F2) else Color(0xFFF5F7F7))
      .border(1.dp, if (selected) activeColor else Color(0xFFE5EBEC), RoundedCornerShape(10.dp))
      .clickable { onClick() }
      .padding(horizontal = 10.dp, vertical = 6.dp),
    contentAlignment = Alignment.Center,
  ) {
    Text(
      text = label,
      color = if (selected) activeColor else Color(0xFF687A80),
      fontSize = 12.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
    )
  }
}

@Composable
fun PendingConfirmationBanner(
  pending: PendingAutomationConfirmation,
  accentCyan: Color,
  accentRed: Color,
  textPrimary: Color,
  textSecondary: Color,
  onConfirm: (pendingId: String, confirmed: Boolean) -> Unit,
  modifier: Modifier = Modifier,
) {
  Column(
    modifier = modifier
      .fillMaxWidth()
      .clip(RoundedCornerShape(14.dp))
      .background(Color(0xFFF6EFE4))
      .border(1.dp, Color(0xFF9D6825), RoundedCornerShape(14.dp))
      .padding(12.dp),
    verticalArrangement = Arrangement.spacedBy(8.dp),
  ) {
    Text(
      text = "Xác nhận thao tác an toàn",
      color = Color(0xFF9D6825),
      fontSize = 13.sp,
      fontWeight = FontWeight.SemiBold,
    )
    if (pending.summary.isNotBlank()) {
      Text(
        text = pending.summary,
        color = textPrimary,
        fontSize = 13.sp,
        fontWeight = FontWeight.Medium,
      )
    }
    if (pending.promptQuestion.isNotBlank()) {
      Text(
        text = pending.promptQuestion,
        color = textSecondary,
        fontSize = 12.sp,
      )
    }
    Row(
      modifier = Modifier.fillMaxWidth(),
      horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
      Button(
        onClick = { onConfirm(pending.pendingId, false) },
        colors = ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = accentRed),
        shape = RoundedCornerShape(10.dp),
        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
        modifier = Modifier
          .weight(1f)
          .heightIn(min = 44.dp)
          .border(1.dp, accentRed.copy(alpha = 0.45f), RoundedCornerShape(10.dp)),
      ) {
        Text("Hủy bỏ", fontSize = 13.sp, fontWeight = FontWeight.Medium, maxLines = 1)
      }
      Button(
        onClick = { onConfirm(pending.pendingId, true) },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
        shape = RoundedCornerShape(10.dp),
        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
        modifier = Modifier
          .weight(1f)
          .heightIn(min = 44.dp),
      ) {
        Text("Xác nhận", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
      }
    }
  }
}

@Composable
fun HouseModeCard(
  houseMode: String,
  canEdit: Boolean,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onSetHouseMode: (String) -> Unit,
  modifier: Modifier = Modifier,
  awayPolicy: AwayPolicyConfig = AwayPolicyConfig(),
  showConfigButton: Boolean = false,
  onOpenAwayConfig: () -> Unit = {},
  isGuestLockedByAway: Boolean = false,
) {
  val normMode = houseMode.trim().uppercase().let { if (it == "AWAY") "AWAY" else "HOME" }
  val awaySummaryText = remember(normMode, awayPolicy) {
    if (normMode == "AWAY") {
      val guestClause = if (awayPolicy.lockGuestTier3) " · Khóa Khách Cấp 3" else " · Cho phép Khách Cấp 3"
      "Tự đóng/tắt ${awayPolicy.autoCloseDevices.size} thiết bị$guestClause"
    } else {
      "Ở nhà: giữ sinh hoạt bình thường, tạm tắt luật đi vắng."
    }
  }
  Column(
    modifier = modifier
      .fillMaxWidth()
      .clip(RoundedCornerShape(16.dp))
      .background(cardBg)
      .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
      .padding(12.dp),
    verticalArrangement = Arrangement.spacedBy(8.dp),
  ) {
    Row(
      modifier = Modifier.fillMaxWidth(),
      horizontalArrangement = Arrangement.SpaceBetween,
      verticalAlignment = Alignment.CenterVertically,
    ) {
      Text(
        text = "Chế độ ngôi nhà",
        color = textPrimary,
        fontSize = 14.sp,
        fontWeight = FontWeight.SemiBold,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        modifier = Modifier.weight(1f, fill = false).padding(end = 6.dp),
      )
      Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        if (showConfigButton && normMode == "AWAY") {
          Text(
            text = "Cấu hình",
            color = accentCyan,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .background(Color(0xFFE6F3F2))
              .border(1.dp, accentCyan.copy(alpha = 0.4f), RoundedCornerShape(999.dp))
              .clickable { onOpenAwayConfig() }
              .padding(horizontal = 10.dp, vertical = 3.dp),
          )
        }
        Text(
          text = if (normMode == "AWAY") "Vắng nhà (AWAY)" else "Ở nhà (HOME)",
          color = if (normMode == "AWAY") Color(0xFF9D6825) else accentCyan,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
          maxLines = 1,
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(if (normMode == "AWAY") Color(0xFFF6EFE4) else Color(0xFFE6F3F2))
            .padding(horizontal = 10.dp, vertical = 3.dp),
        )
      }
    }
    Text(
      text = awaySummaryText,
      color = textSecondary,
      fontSize = 11.sp,
    )
    if (isGuestLockedByAway) {
      Text(
        text = "Nhà đang ở chế độ Vắng nhà · Quyền điều khiển Khách tạm khóa.",
        color = Color(0xFF9D6825),
        fontSize = 11.sp,
        fontWeight = FontWeight.Medium,
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(10.dp))
          .background(Color(0xFFF6EFE4))
          .border(1.dp, Color(0xFF9D6825).copy(alpha = 0.35f), RoundedCornerShape(10.dp))
          .padding(horizontal = 10.dp, vertical = 7.dp),
      )
    }
    if (canEdit) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Button(
          onClick = { onSetHouseMode("HOME") },
          colors = ButtonDefaults.buttonColors(
            containerColor = if (normMode == "HOME") accentCyan else Color(0xFFF5F7F7),
            contentColor = if (normMode == "HOME") Color.White else textPrimary,
          ),
          shape = RoundedCornerShape(10.dp),
          contentPadding = PaddingValues(horizontal = 10.dp, vertical = 8.dp),
          modifier = Modifier
            .weight(1f)
            .heightIn(min = 44.dp)
            .border(
              1.dp,
              if (normMode == "HOME") accentCyan else cardBorder,
              RoundedCornerShape(10.dp),
            ),
        ) {
          Text("Ở nhà (HOME)", fontSize = 12.sp, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        Button(
          onClick = { onSetHouseMode("AWAY") },
          colors = ButtonDefaults.buttonColors(
            containerColor = if (normMode == "AWAY") Color(0xFF9D6825) else Color(0xFFF5F7F7),
            contentColor = if (normMode == "AWAY") Color.White else textPrimary,
          ),
          shape = RoundedCornerShape(10.dp),
          contentPadding = PaddingValues(horizontal = 10.dp, vertical = 8.dp),
          modifier = Modifier
            .weight(1f)
            .heightIn(min = 44.dp)
            .border(
              1.dp,
              if (normMode == "AWAY") Color(0xFF9D6825) else cardBorder,
              RoundedCornerShape(10.dp),
            ),
        ) {
          Text("Vắng nhà (AWAY)", fontSize = 12.sp, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
      }
    } else {
      Text(
        text = "Chỉ Chủ nhà và Thành viên gia đình có thể đổi chế độ nhà.",
        color = textSecondary,
        fontSize = 11.sp,
      )
    }
  }
}

@Composable
fun AwayPolicyConfigDialog(
  currentPolicy: AwayPolicyConfig,
  devices: List<HardwareDevice>,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onSave: (AwayPolicyConfig) -> Unit,
) {
  var lockGuestTier3 by remember(currentPolicy) { mutableStateOf(currentPolicy.lockGuestTier3) }
  var selectedAutoClose by remember(currentPolicy) {
    mutableStateOf(currentPolicy.autoCloseDevices.toSet())
  }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = "Cấu hình chế độ Vắng nhà",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .heightIn(max = 420.dp)
          .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Row(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(Color(0xFFF5F7F7))
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Khóa toàn bộ Khách (Cấp 3) khi Vắng nhà",
            color = textPrimary,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            modifier = Modifier.weight(1f).padding(end = 8.dp),
          )
          Switch(
            checked = lockGuestTier3,
            onCheckedChange = { lockGuestTier3 = it },
            colors = SwitchDefaults.colors(
              checkedThumbColor = Color.White,
              checkedTrackColor = accentCyan,
              uncheckedThumbColor = textSecondary,
              uncheckedTrackColor = cardBorder,
            ),
          )
        }

        Text(
          text = "Thiết bị tự đóng / tắt khi bật Vắng nhà:",
          color = textPrimary,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
        )

        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
          devices.forEach { dev ->
            val enabled = dev.serverId in selectedAutoClose
            val actionLabel = when {
              !enabled -> "Giữ nguyên"
              dev.serverId == "main_door" -> "Tự đóng"
              else -> "Tự tắt"
            }
            Row(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(10.dp))
                .background(if (enabled) Color(0xFFF8FCFC) else Color(0xFFF5F7F7))
                .border(1.dp, if (enabled) Color(0xFFB9DEDB) else cardBorder, RoundedCornerShape(10.dp))
                .padding(horizontal = 10.dp, vertical = 7.dp),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              Column(
                modifier = Modifier.weight(1f).padding(end = 8.dp),
                verticalArrangement = Arrangement.spacedBy(2.dp),
              ) {
                Text(
                  text = dev.name,
                  color = textPrimary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis,
                )
                if (dev.gpioLabel.isNotBlank()) {
                  Text(
                    text = dev.gpioLabel,
                    color = textSecondary,
                    fontSize = 10.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                }
                Text(
                  text = actionLabel,
                  color = if (enabled) accentCyan else textSecondary,
                  fontSize = 11.sp,
                  fontWeight = if (enabled) FontWeight.Medium else FontWeight.Normal,
                )
              }
              Switch(
                checked = enabled,
                onCheckedChange = { checked ->
                  selectedAutoClose = if (checked) {
                    selectedAutoClose + dev.serverId
                  } else {
                    selectedAutoClose - dev.serverId
                  }
                },
                colors = SwitchDefaults.colors(
                  checkedThumbColor = Color.White,
                  checkedTrackColor = accentCyan,
                  uncheckedThumbColor = textSecondary,
                  uncheckedTrackColor = cardBorder,
                ),
              )
            }
          }
        }

        Text(
          text = "Cảm biến môi trường & an ninh luôn hoạt động 24/7. Muốn thêm luật theo cảm biến/giờ, mở tab Tự động hoặc nói với Trợ lý AI.",
          color = textSecondary,
          fontSize = 11.sp,
        )
      }
    },
    confirmButton = {
      Button(
        onClick = {
          val orderedIds = devices.map { it.serverId }.filter { it in selectedAutoClose } +
            selectedAutoClose.filter { id -> devices.none { it.serverId == id } }
          onSave(
            AwayPolicyConfig(
              lockGuestTier3 = lockGuestTier3,
              autoCloseDevices = orderedIds,
            )
          )
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
        shape = RoundedCornerShape(10.dp),
      ) {
        Text("Lưu cấu hình", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary, fontSize = 13.sp)
      }
    },
  )
}

@Composable
fun IsolatedCommandInputRow(
  onSend: (String) -> Unit,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  placeholder: String = "Nhập lệnh nhanh...",
  enabled: Boolean = true,
  modifier: Modifier = Modifier,
) {
  var draft by remember { mutableStateOf("") }
  val submit = {
    val clean = draft.trim()
    if (enabled && clean.isNotEmpty()) {
      onSend(clean)
      draft = ""
    }
  }
  Row(
    modifier = modifier.fillMaxWidth(),
    horizontalArrangement = Arrangement.spacedBy(8.dp),
    verticalAlignment = Alignment.CenterVertically,
  ) {
    OutlinedTextField(
      value = draft,
      onValueChange = { draft = it },
      enabled = enabled,
      singleLine = true,
      placeholder = { Text(placeholder, color = textSecondary, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis) },
      keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
      keyboardActions = KeyboardActions(onSend = { submit() }),
      colors = OutlinedTextFieldDefaults.colors(
        focusedTextColor = textPrimary,
        unfocusedTextColor = textPrimary,
        focusedContainerColor = cardBg,
        unfocusedContainerColor = cardBg,
        disabledContainerColor = cardBg.copy(alpha = 0.6f),
        focusedBorderColor = accentCyan,
        unfocusedBorderColor = cardBorder,
        disabledBorderColor = cardBorder.copy(alpha = 0.6f),
        cursorColor = accentCyan,
      ),
      shape = RoundedCornerShape(10.dp),
      modifier = Modifier.weight(1f),
    )
    Button(
      onClick = submit,
      enabled = enabled,
      colors = ButtonDefaults.buttonColors(
        containerColor = accentCyan,
        contentColor = Color.White,
        disabledContainerColor = accentCyan.copy(alpha = 0.45f),
        disabledContentColor = Color.White.copy(alpha = 0.8f),
      ),
      shape = RoundedCornerShape(10.dp),
      contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
      modifier = Modifier.heightIn(min = 48.dp),
    ) {
      Text("Gửi", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
    }
  }
}

@Composable
fun QrCodeImage(
  content: String,
  sizeDp: Int = 200,
  modifier: Modifier = Modifier,
) {
  val bitmap: ImageBitmap? = remember(content) {
    if (content.isBlank()) {
      null
    } else {
      try {
        val px = 512
        val hints = mapOf(
          EncodeHintType.MARGIN to 1,
          EncodeHintType.CHARACTER_SET to "UTF-8",
        )
        val matrix = QRCodeWriter().encode(content, BarcodeFormat.QR_CODE, px, px, hints)
        val pixels = IntArray(px * px)
        for (y in 0 until px) {
          val offset = y * px
          for (x in 0 until px) {
            pixels[offset + x] = if (matrix[x, y]) AndroidColor.BLACK else AndroidColor.WHITE
          }
        }
        Bitmap.createBitmap(pixels, px, px, Bitmap.Config.ARGB_8888).asImageBitmap()
      } catch (_: Exception) {
        null
      }
    }
  }

  if (bitmap != null) {
    Box(
      modifier = modifier
        .clip(RoundedCornerShape(12.dp))
        .background(Color.White)
        .border(1.dp, Color(0xFFE5EBEC), RoundedCornerShape(12.dp))
        .padding(10.dp),
      contentAlignment = Alignment.Center,
    ) {
      Image(
        bitmap = bitmap,
        contentDescription = "Mã QR mời khách",
        modifier = Modifier.size(sizeDp.dp),
        contentScale = ContentScale.Fit,
        filterQuality = FilterQuality.None,
      )
    }
  }
}

fun formatRemainingTtlVi(
  expiresAtEpochSec: Double?,
  nowEpochSec: Double,
  fallbackLabel: String = "",
): String {
  if (expiresAtEpochSec == null || expiresAtEpochSec <= 0.0) {
    return fallbackLabel.ifBlank { "Đang đồng bộ..." }
  }
  val diff = (expiresAtEpochSec - nowEpochSec).toLong()
  if (diff <= 0L) return "Đã hết hạn"
  val days = diff / 86400L
  val hours = (diff % 86400L) / 3600L
  val minutes = (diff % 3600L) / 60L
  val seconds = diff % 60L
  return when {
    days > 0 -> "Còn ${days} ngày ${hours} giờ"
    hours > 0 -> "Còn ${hours} giờ ${minutes} phút"
    minutes > 0 -> "Còn ${minutes} phút ${seconds} giây"
    else -> "Còn ${seconds} giây"
  }
}
