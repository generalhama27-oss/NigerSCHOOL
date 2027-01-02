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
        if (!button.isDisplayed()) throw AssertionError("Button outside viewport [$label]")
        button.performClick()
    }

    private fun visible(label:String) {
        try {
            ui.waitUntil(15000) { ui.onAllNodesWithText(label, substring=true)
            .fetchSemanticsNodes().isNotEmpty() }
        } catch (e: ComposeTimeoutException) {
            throw AssertionError("Missing demonstration text [$label]",e)
        }
        if (!ui.onAllNodesWithText(label, substring=true).onFirst().isDisplayed())
            throw AssertionError("Text outside viewport [$label]")
    }

    private fun scroll(index:Int) {
        ui.onNode(hasScrollToIndexAction()).performScrollToIndex(index)
        ui.waitForIdle()
    }

    @Test fun translatedFamilyTabs() {
        val original = java.util.Locale.getDefault()
        try {
            for (language in listOf("fr", "en", "ha")) {
                val enter = t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu")
                visible(enter)
                ui.runOnIdle { java.util.Locale.setDefault(java.util.Locale.forLanguageTag(language)) }
                click(enter)
                val fees = t("Frais","Fees","Kuɗi")
                click(fees)
                visible("· 22000 XOF")
                click("Collège Horizon Démo")
                click(fees)
                visible("· 0 XOF")
                scroll(0)
                click(t("Quitter","Exit","Fita"))
            }
        } finally {
            java.util.Locale.setDefault(original)
        }
    }

    private fun openReport() {
        ui.onNodeWithText(t("Bulletin PDF","Report PDF","Sakamako PDF")).performScrollTo().performClick()
        visible("1 / 1")
        click(t("Fermer","Close","Rufe"))
    }

    @Test fun twoSchoolsThreeChildren() {
        ui.onNodeWithContentDescription("NigerSCHOOL").assertIsDisplayed()
        click(t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu"))
        visible("Apprendre et grandir ensemble")
        scroll(2)
        visible("Fractions")
        click("Exercice.pdf")
        visible("1 / 2")
        click("›")
        visible("2 / 2")
        click(t("Fermer","Close","Rufe"))
        scroll(0)
        click(t("Bulletins","Reports","Sakamako"))
        scroll(2)
        visible("14.33 / 20")
        openReport()
        scroll(0)
        val fees=t("Frais","Fees","Kuɗi")
        val feed=t("Actualités","Updates","Labari")
        click(fees)
        visible("· 22000 XOF")
        click("Ibrahim Démo")
        click(feed)
        scroll(2)
        visible("Atelier de dessin")
        scroll(0)
        ui.onNodeWithText("Fractions").assertDoesNotExist()
        click("Collège Horizon Démo")
        visible("Ouvrir de nouveaux horizons")
        scroll(2)
        visible("Compréhension de texte")
        scroll(0)
        ui.onNodeWithText("Exercice.pdf").assertDoesNotExist()
        click(t("Présences","Attendance","Halarta"))
        scroll(2)
        visible("5 min")
        scroll(0)
        click(fees)
        visible("· 0 XOF")
        click(t("Bulletins","Reports","Sakamako"))
        scroll(2)
        visible("69.17 / 100")
        openReport()
        scroll(0)
        click(t("Quitter","Exit","Fita"))
        visible(t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu"))
    }
}
