package ne.nigerschool.parents

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Rule
import org.junit.Test

class RehearsalTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    private fun click(label:String) {
        val button = ui.onNode(hasText(label) and hasClickAction())
        if (button.fetchSemanticsNode().config.contains(androidx.compose.ui.semantics.SemanticsProperties.Selected)) {
            button.performScrollTo()
        }
        button.assertIsDisplayed().performClick()
    }

    private fun visible(label:String) {
        try {
            ui.waitUntil(15000) { ui.onAllNodesWithText(label, substring=true)
            .fetchSemanticsNodes().isNotEmpty() }
        } catch (e: ComposeTimeoutException) {
            throw AssertionError("Missing demonstration text [$label]",e)
        }
        ui.onAllNodesWithText(label, substring=true).onFirst().assertIsDisplayed()
    }

    @Test fun twoSchoolsThreeChildren() {
        click(t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu"))
        visible("Fractions")
        click("Exercice.pdf")
        visible("1 / 2")
        click("›")
        visible("2 / 2")
        click(t("Fermer","Close","Rufe"))
        val fees=t("Frais","Fees","Kuɗi")
        val feed=t("Actualités","Updates","Labari")
        click(fees)
        visible("· 22000 XOF")
        click("Ibrahim Démo")
        click(feed)
        visible("Atelier de dessin")
        ui.onNodeWithText("Fractions").assertDoesNotExist()
        click("Collège Horizon Démo")
        visible("Compréhension de texte")
        ui.onNodeWithText("Exercice.pdf").assertDoesNotExist()
        click(t("Présences","Attendance","Halarta"))
        visible("5 min")
        click(fees)
        visible("· 0 XOF")
        click(t("Bulletins","Reports","Sakamako"))
        visible("69.17 / 100")
        click(t("Quitter","Exit","Fita"))
        visible(t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu"))
    }
}
