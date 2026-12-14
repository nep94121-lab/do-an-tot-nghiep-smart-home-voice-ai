package vn.edu.hust.seee.smarthome.ui.main

import androidx.activity.ComponentActivity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithText
import kotlinx.coroutines.flow.flow
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.DataRepository

/** UI tests for [vn.edu.hust.seee.smarthome.ui.main.MainScreen]. */
class MainScreenTest {

  @get:Rule val composeTestRule = createAndroidComposeRule<ComponentActivity>()

  @Before
  fun setup() {
    val fakeRepo = object : DataRepository {
      override val data = flow { emit(listOf("Sample")) }
    }
    val vm = MainScreenViewModel(fakeRepo)
    composeTestRule.setContent {
      MainScreen(onItemClick = {}, viewModel = vm)
    }
  }

  @Test
  fun mainScreen_renders() {
    composeTestRule.onNodeWithText("Yêu cầu xác thực để điều khiển nhà").assertIsDisplayed()
  }

  @Test
  fun loginGate_hidesTestRoleBackdoorAndBottomTabsBeforeAuth() {
    composeTestRule.onAllNodesWithText("Đăng nhập").onFirst().assertIsDisplayed()
    composeTestRule.onNodeWithText("Quét mã QR mời khách").assertIsDisplayed()
    assert(composeTestRule.onAllNodesWithText("Vai trò thử", substring = true).fetchSemanticsNodes().isEmpty())
    assert(composeTestRule.onAllNodesWithText("Thiết bị").fetchSemanticsNodes().isEmpty())
  }
}
