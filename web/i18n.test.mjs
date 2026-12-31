import { test } from "node:test";
import assert from "node:assert/strict";
import { translate } from "./i18n.ts";

test("Portail, assistant et erreurs de scolarité dans les trois langues", () => {
  const keys = ["Connexion", "Permissions par rôle", "Identité de l’établissement",
    "class_full", "invalid_family", "later_year_required", "registration_conflict",
    "duplicate_parent", "invalid_year", "year_exists", "not_found"];
  for (const key of keys) {
    const translations = ["fr", "en", "ha"].map(lang => translate(lang)(key));
    assert.equal(new Set(translations).size, 3, key);
    if (key.includes("_")) assert(!translations.includes(key));
  }
  assert.equal(translate("ha")("Connexion"), "Shiga");
  assert.equal(translate("en")("Connexion"), "Sign in");
});
