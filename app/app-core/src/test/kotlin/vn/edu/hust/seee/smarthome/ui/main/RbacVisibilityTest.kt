package vn.edu.hust.seee.smarthome.ui.main

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertTrue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Before
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.DataRepository
import vn.edu.hust.seee.smarthome.data.SimpleActionOutcome
import vn.edu.hust.seee.smarthome.ui.main.models.parseSnapshotJson

@OptIn(ExperimentalCoroutinesApi::class)
class RbacVisibilityTest {

  @Before
  fun setUp() {
    Dispatchers.setMain(UnconfinedTestDispatcher())
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  @Test
  fun smartHomeAppState_hasNoClientSideTestRoleBackdoorField() {
    val fieldNames = SmartHomeAppState::class.java.declaredFields.map { it.name.lowercase() }
    assertFalse(fieldNames.any { it.contains("testrole") || it.contains("vaitrothu") })
  }

  @Test
  fun visibleDevicesAndAutomationRbac_enforceStrictTierRules() {
    val unauth = SmartHomeAppState(isAuthenticated = false, selectedTier = 0)
    assertTrue(unauth.visibleDevices().isEmpty())
    assertFalse(unauth.canAccessAutomation)
    assertFalse(unauth.canToggleServerMode)
    assertFalse(unauth.canManageAutomationItem("tuan_anh"))

    val tier1 = SmartHomeAppState(
      isAuthenticated = true,
      selectedTier = 1,
      currentUserId = "tuan_anh",
    )
    assertEquals(6, tier1.visibleDevices().size)
    assertTrue(tier1.canAccessAutomation)
    assertTrue(tier1.canToggleServerMode)
    assertTrue(tier1.canManageAutomationItem("thanh_vien_a"))
    assertTrue(tier1.canManageAutomationItem("tuan_anh"))

    val tier2 = SmartHomeAppState(
      isAuthenticated = true,
      selectedTier = 2,
      currentUserId = "thanh_vien_a",
    )
    assertEquals(
      setOf("living_room_light", "bedroom_light", "garden_pump", "speaker_amp"),
      tier2.visibleDevices().map { it.id }.toSet(),
    )
    assertTrue(tier2.canAccessAutomation)
    assertFalse(tier2.canToggleServerMode)
    assertTrue(tier2.canManageAutomationItem("thanh_vien_a"))
    assertFalse(tier2.canManageAutomationItem("tuan_anh"))
    assertFalse(tier2.canManageAutomationItem(""))

    val tier3 = SmartHomeAppState(
      isAuthenticated = true,
      selectedTier = 3,
      currentUserId = "khach_c",
    )
    assertEquals(
      setOf("living_room_light", "bedroom_light"),
      tier3.visibleDevices().map { it.id }.toSet(),
    )
    assertFalse(tier3.canAccessAutomation)
    assertFalse(tier3.canToggleServerMode)
    assertFalse(tier3.canManageAutomationItem("khach_c"))
    assertFalse(tier3.canManageAutomationItem("tuan_anh"))
  }

  @Test
  fun toggleServerMode_blockedForNonTier1AndNeverFlipsOnServerReject() {
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }
      var setServerModeCalls = 0
      override suspend fun setServerMode(serverConnected: Boolean): SimpleActionOutcome {
        setServerModeCalls++
        return SimpleActionOutcome(ok = false, rbacBlocked = true, error = "403 Forbidden")
      }
    }
    val vm = MainScreenViewModel(repo)

    // Tier 2 cannot call setServerMode or flip isOnlineMode
    vm.applyParsedSnapshot(
      parseSnapshotJson("""{"revision_seq":1,"authenticated":true,"current_tier":2,"current_user_id":"thanh_vien_a","server_connected":true}""")!!
    )
    assertTrue(vm.appState.value.isOnlineMode)
    vm.toggleServerMode()
    assertEquals(0, repo.setServerModeCalls)
    assertTrue(vm.appState.value.isOnlineMode)

    // Tier 1 calls server; if server rejects (403/401), isOnlineMode stays unchanged
    vm.applyParsedSnapshot(
      parseSnapshotJson("""{"revision_seq":2,"authenticated":true,"current_tier":1,"current_user_id":"tuan_anh","server_connected":true}""")!!
    )
    vm.toggleServerMode()
    assertEquals(1, repo.setServerModeCalls)
    assertTrue(vm.appState.value.isOnlineMode)
  }
}
