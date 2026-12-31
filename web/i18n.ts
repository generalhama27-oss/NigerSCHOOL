const messages: Record<string, [string, string]> = {
  Direction: ["School management", "Shugabanci"],
  Enseignant: ["Teacher", "Malami"],
  Comptable: ["Accountant", "Akawu"],
  Surveillance: ["Supervision", "Kulawa"],
  "Responsable de cycle": ["Cycle manager", "Mai kula da mataki"],
  Secrétariat: ["School office", "Sakatariya"],
  Parent: ["Parent", "Iyaye"],
  Élève: ["Student", "Ɗalibi"],
  "Ce portail est réservé au personnel.": [
    "This portal is for staff only.",
    "Wannan shafi na ma’aikata ne kawai.",
  ],
  "Identifiant ou mot de passe incorrect.": [
    "Incorrect username or password.",
    "Sunan shiga ko kalmar sirri ba daidai ba.",
  ],
  "Saisissez le code de votre application de sécurité.": [
    "Enter your authenticator code.",
    "Shigar da lambar manhajar tsaro.",
  ],
  "Code incorrect ou déjà utilisé.": [
    "Incorrect or previously used code.",
    "Lambar ba daidai ba ce ko an riga an yi amfani da ita.",
  ],
  "Activez le second facteur sur le réseau de l’école.": [
    "Set up two-factor authentication on the school network.",
    "Kunna tantancewa ta matakai biyu a cibiyar sadarwar makaranta.",
  ],
  "Identifiant indisponible.": [
    "Username unavailable.",
    "Ba a iya amfani da wannan sunan shiga.",
  ],
  "Choisissez un nouveau mot de passe de 10 caractères ou plus, dont 5 distincts.":
    [
      "Use at least 10 characters, including 5 distinct characters.",
      "Yi amfani da aƙalla haruffa 10, ciki har da 5 mabambanta.",
    ],
  "Mot de passe actuel incorrect.": [
    "Incorrect current password.",
    "Kalmar sirri ta yanzu ba daidai ba ce.",
  ],
  "L’espace élève n’est pas ouvert.": [
    "The student portal is closed.",
    "Ba a buɗe shafin ɗalibai ba.",
  ],
  "Trop de tentatives. Réessayez plus tard.": [
    "Too many attempts. Try again later.",
    "An yi ƙoƙari da yawa. Sake gwadawa daga baya.",
  ],
  "Accès refusé.": ["Access denied.", "An hana shiga."],
  "Compte de plateforme non pris en charge.": [
    "Platform accounts are not supported here.",
    "Ba a karɓar asusun dandali a nan.",
  ],
  "Session expirée. Reconnectez-vous.": [
    "Session expired. Sign in again.",
    "Lokacin shiga ya ƙare. Sake shiga.",
  ],
  "Vérifiez les champs saisis.": [
    "Check your entries.",
    "Duba bayanan da ka shigar.",
  ],
  "Opération impossible. Vérifiez vos droits.": [
    "Action failed. Check your permissions.",
    "An kasa yin aikin. Duba izinin ka.",
  ],
  "Mot de passe actuel": ["Current password", "Kalmar sirri ta yanzu"],
  "Nouveau mot de passe": ["New password", "Sabuwar kalmar sirri"],
  "10 caractères minimum, dont 5 distincts.": [
    "At least 10 characters, including 5 distinct characters.",
    "Aƙalla haruffa 10, ciki har da 5 mabambanta.",
  ],
  "Changer le mot de passe": ["Change password", "Canza kalmar sirri"],
  "ESPACE DU PERSONNEL": ["STAFF PORTAL", "SHAFIN MA’AIKATA"],
  "Votre école,": ["Your school,", "Makarantarku,"],
  "au quotidien": ["every day", "kowace rana"],
  "Première connexion": ["First sign-in", "Shiga na farko"],
  Annuler: ["Cancel", "Soke"],
  Connexion: ["Sign in", "Shiga"],
  "Accédez à votre espace de travail.": [
    "Access your workspace.",
    "Shiga wurin aikinka.",
  ],
  Identifiant: ["Username", "Sunan shiga"],
  "Mot de passe": ["Password", "Kalmar sirri"],
  "Afficher ou masquer le mot de passe": [
    "Show or hide password",
    "Nuna ko ɓoye kalmar sirri",
  ],
  "Code de sécurité à distance": [
    "Remote access code",
    "Lambar shiga daga nesa",
  ],
  "Code de sécurité": ["Security code", "Lambar tsaro"],
  "Se connecter": ["Sign in", "Shiga"],
  "Mot de passe provisoire à transmettre en privé": [
    "Share this temporary password privately",
    "A aika wannan kalmar sirri ta wucin gadi a ɓoye",
  ],
  Masquer: ["Hide", "Ɓoye"],
  Langue: ["Language", "Harshe"],
  Profil: ["Profile", "Bayanan asusu"],
  Menu: ["Menu", "Jerin ayyuka"],
  "Année à définir": ["Year not set", "Ba a saita shekara ba"],
  "Aucune inscription active.": [
    "No active enrolments.",
    "Babu rajista mai aiki.",
  ],
  Rechercher: ["Search", "Nema"],
  "Nouvel utilisateur": ["Add user", "Ƙara mai amfani"],
  "Nouveau compte": ["New account", "Sabon asusu"],
  "Compte enregistré.": ["Account saved.", "An adana asusu."],
  Rôle: ["Role", "Mukami"],
  "Compte actif": ["Active account", "Asusu mai aiki"],
  "Réinitialiser le mot de passe de": [
    "Reset password for",
    "Sake saita kalmar sirri ta",
  ],
  Réinitialiser: ["Reset", "Sake saita"],
  Enregistrer: ["Save", "Adana"],
  Actif: ["Active", "Yana aiki"],
  Inactif: ["Inactive", "Ba ya aiki"],
  Modifier: ["Edit", "Gyara"],
  "Aucun résultat.": ["No results.", "Babu sakamako."],
  "Permissions par rôle": ["Role permissions", "Izini bisa mukami"],
  "Les changements concernent tous les comptes du rôle dans cette école. La gestion des accès reste réservée aux directions habilitées.":
    [
      "Changes affect all accounts with this role at this school. Only authorised school managers can manage access.",
      "Canje-canje sun shafi duk masu wannan mukami a makarantar. Shugabannin da aka ba izini kawai za su iya sarrafa shiga.",
    ],
  "Permissions enregistrées.": ["Permissions saved.", "An adana izini."],
  Effectifs: ["Enrolment figures", "Yawan ɗalibai"],
  Annuaire: ["Directory", "Jerin asusu"],
  "Accès à distance": ["Remote access", "Shiga daga nesa"],
  "Sur le réseau local, associez une application de sécurité pour vos connexions à distance.":
    [
      "Connect an authenticator on the local network to sign in remotely.",
      "Haɗa manhajar tsaro a cibiyar sadarwar makaranta don shiga daga nesa.",
    ],
  "Conservez ces codes de secours en lieu sûr.": [
    "Store these recovery codes safely.",
    "Ajiye waɗannan lambobin madadin a wuri mai aminci.",
  ],
  "Clé à saisir dans votre application": [
    "Enter this key in your app",
    "Shigar da wannan maɓalli a manhajarka",
  ],
  "Code à six chiffres": ["Six-digit code", "Lamba mai lambobi shida"],
  Activer: ["Enable", "Kunna"],
  Configurer: ["Set up", "Saita"],
  Établissement: ["School", "Makaranta"],
  "Organisation scolaire": ["School structure", "Tsarin makaranta"],
  Modules: ["Modules", "Sassa"],
  Vérification: ["Review", "Dubawa"],
  "Identité de l’établissement": ["School details", "Bayanan makaranta"],
  "Année et cycles": ["Year and cycles", "Shekara da matakai"],
  "Modules disponibles": ["Available modules", "Sassan da ake da su"],
  "Vérifiez vos choix": ["Review your choices", "Duba zaɓuɓɓukanka"],
  Présences: ["Attendance", "Halarta"],
  Finance: ["Finance", "Kuɗi"],
  Messagerie: ["Messaging", "Saƙonni"],
  Devoirs: ["Homework", "Aikin gida"],
  Discipline: ["Discipline", "Tarbiyya"],
  Documents: ["Documents", "Takardu"],
  Français: ["French", "Faransanci"],
  Anglais: ["English", "Turanci"],
  Haoussa: ["Hausa", "Hausa"],
  Maternelle: ["Preschool", "Gidan reno"],
  Primaire: ["Primary", "Firamare"],
  Collège: ["Lower secondary", "Ƙaramar sakandare"],
  Lycée: ["Upper secondary", "Babbar sakandare"],
  CONFIGURATION: ["SETTINGS", "SAITUNA"],
  Portail: ["Portal", "Shafin aiki"],
  "Configuration enregistrée": ["Settings saved", "An adana saituna"],
  "Modifier les paramètres": ["Edit settings", "Gyara saituna"],
  ÉTAPE: ["STEP", "MATAKI"],
  SUR: ["OF", "CIKIN"],
  "Choisir un logo": ["Choose a logo", "Zaɓi tambari"],
  Retirer: ["Remove", "Cire"],
  Couleur: ["Colour", "Launi"],
  "Nom de l’établissement": ["School name", "Sunan makaranta"],
  Ville: ["City", "Gari"],
  Adresse: ["Address", "Adireshi"],
  Téléphone: ["Phone", "Waya"],
  "Adresse e-mail": ["Email address", "Adireshin imel"],
  "Langue par défaut": ["Default language", "Harshen asali"],
  "Format du matricule": ["Student ID format", "Tsarin lambar ɗalibi"],
  "Exemple de format": ["Example format", "Misalin tsari"],
  ou: ["or", "ko"],
  "Début de l’année": ["Start of year", "Farkon shekara"],
  "Fin de l’année": ["End of year", "Ƙarshen shekara"],
  "Les dates de l’année en cours et les niveaux existants sont protégés.": [
    "Current year dates and existing levels are protected.",
    "An kare ranakun shekarar yanzu da matakan da ake da su.",
  ],
  "Les nouvelles périodes sont réparties à parts égales.": [
    "New periods are evenly spaced.",
    "An raba sababbin zanguna daidai.",
  ],
  Périodes: ["Periods", "Zanguna"],
  Semestres: ["Semesters", "Zanguna biyu"],
  Trimestres: ["Terms", "Zanguna uku"],
  "Évaluation par compétences": [
    "Competency-based assessment",
    "Tantance ƙwarewa",
  ],
  "Barème sur": ["Maximum score", "Iyakacin maki"],
  "Niveaux séparés par des virgules": [
    "Levels separated by commas",
    "Raba matakai da waƙafi",
  ],
  "Ces préférences prépareront l’accès aux modules au fil de leur développement.":
    [
      "These settings control access as modules become available.",
      "Waɗannan saituna za su tsara damar shiga sassa yayin da ake ƙara su.",
    ],
  Du: ["From", "Daga"],
  au: ["to", "zuwa"],
  Sur: ["Out of", "Cikin"],
  Compétences: ["Competencies", "Ƙwarewa"],
  "Aucun module optionnel": ["No optional modules", "Babu ƙarin sashe"],
  Retour: ["Back", "Baya"],
  Continuer: ["Continue", "Ci gaba"],
  "Vérifiez les dates et ajoutez au moins un niveau par cycle.": [
    "Check dates and add at least one level per cycle.",
    "Duba ranaku, ƙara aƙalla aji ɗaya a kowane mataki.",
  ],
  "Choisissez une image PNG ou JPEG de moins de 5 Mo.": [
    "Select a PNG or JPEG under 5 MB.",
    "Zaɓi hoton PNG ko JPEG ƙasa da MB 5.",
  ],
  "Saisissez votre code de sécurité.": [
    "Enter your security code.",
    "Shigar da lambar tsaro.",
  ],
  "Identifiants incorrects ou session expirée.": [
    "Invalid login or expired session.",
    "Bayanan shiga ba daidai ba ko lokaci ya ƙare.",
  ],
  "Accès réservé à la direction.": [
    "School management only.",
    "Na shugabanci kawai.",
  ],
  "Impossible de traiter la demande.": [
    "Unable to process request.",
    "An kasa aiwatar da buƙata.",
  ],
  "Les dates de l’année en cours sont protégées.": [
    "Current school year dates are protected.",
    "An kare ranakun shekarar karatu ta yanzu.",
  ],
  "Impossible de supprimer un cycle existant.": [
    "An existing cycle cannot be removed.",
    "Ba za a iya cire matakin da yake akwai ba.",
  ],
  "Conservez les niveaux et le mode d’évaluation existants.": [
    "Keep existing levels and assessment methods.",
    "Bar matakai da tsarin tantancewa yadda suke.",
  ],
  "Périodes verrouillées.": ["Periods are locked.", "An kulle zanguna."],
  "Configuration modifiée ailleurs. Rechargez la page.": [
    "Settings changed elsewhere. Reload the page.",
    "An canza saituna a wani wuri. Sabunta shafin.",
  ],
  "Conflit avec une année, un niveau ou une période déjà utilisée.": [
    "Year, level or period already in use.",
    "An riga an yi amfani da shekara, aji ko zango.",
  ],
  "Réseau indisponible.": ["Network unavailable.", "Babu hanyar sadarwa."],
};
const issues: Record<string, [string, string, string]> = {
  class_full: ["Classe complète.", "Class full.", "Aji ya cika."],
  later_year_required: [
    "Choisissez une année postérieure à la dernière inscription.",
    "Select a year after the last enrolment.",
    "Zaɓi shekarar da ta biyo bayan rajista ta ƙarshe.",
  ],
  registration_conflict: [
    "Inscription en conflit. Vérifiez la classe et le matricule.",
    "Enrolment conflict. Check class and student ID.",
    "An samu matsala. Duba aji da lambar ɗalibi.",
  ],
  duplicate_parent: [
    "Ce responsable est déjà lié.",
    "Guardian already linked.",
    "An riga an haɗa mai kula.",
  ],
  invalid_family: [
    "Désignez un contact principal et au moins un responsable légal.",
    "Choose one primary contact and at least one legal guardian.",
    "Zaɓi babban abokin tuntuɓa guda ɗaya da mai kula bisa doka aƙalla ɗaya.",
  ],
  invalid_year: [
    "Les dates doivent suivre l’année en cours et couvrir 90 à 366 jours.",
    "Dates must follow the current year and span 90 to 366 days.",
    "Ranakun su biyo bayan shekarar yanzu kuma su ƙunshi kwanaki 90 zuwa 366.",
  ],
  year_exists: [
    "La prochaine année est déjà préparée.",
    "Next year is already prepared.",
    "An riga an shirya shekara mai zuwa.",
  ],
  not_found: [
    "Dossier introuvable.",
    "Record not found.",
    "Ba a sami bayanan ba.",
  ],
};
export function translate(lang: string) {
  return (label: string) =>
    issues[label]?.[lang === "fr" ? 0 : lang === "ha" ? 2 : 1] ??
    (lang === "fr"
      ? label
      : (messages[label]?.[lang === "ha" ? 1 : 0] ?? label));
}
