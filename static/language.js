const translations = {
  en: {
    site_title: "Government Scheme Recommender",
    brand_name: "Government Scheme Recommender",
    login: "Login",
    signup: "Sign up",
    logout: "Logout",
    home_heading: "Find Government Schemes That Match You",
    home_subheading: "Login or create an account to get eligible details .",
    email: "Email",
    password: "Password",
    set_password: "Set password",
    name: "Name",
    dashboard_title: "Enter Your Details",
    age: "Age",
    income: "Annual Income",
    gender: "Gender",
    caste: "Caste",
    region: "Region",
    occupation: "Occupation",
    state: "State",
    overall: "Overall",
    male: "Male",
    female: "Female",
    general: "General",
    obc: "OBC",
    sc: "SC",
    st: "ST",
    urban: "Urban",
    rural: "Rural",
    student: "Student",
    farmer: "Farmer",
    employee: "Employee",
    unemployed: "Unemployed",
    get_schemes: "Get Schemes",
    results_title: "Top Recommended Schemes",
    match_score: "Match Score",
    view_details: "View Details",
    benefits: "Benefits",
    process: "Process",
    documents: "Documents",
    official_website: "Visit Official Website",
    back: "Back"
  },
  hi: {
    site_title: "सरकारी योजना अनुशंसक",
    brand_name: "सरकारी योजना अनुशंसक",
    login: "लॉगिन",
    signup: "साइन अप",
    logout: "लॉगआउट",
    home_heading: "अपने लिए सही सरकारी योजनाएँ खोजें",
    home_subheading: "मशीन लर्निंग आधारित व्यक्तिगत अनुशंसाएँ पाने के लिए लॉगिन करें या खाता बनाएं।",
    email: "ईमेल",
    password: "पासवर्ड",
    set_password: "पासवर्ड सेट करें",
    name: "नाम",
    dashboard_title: "अपनी जानकारी दर्ज करें",
    age: "आयु",
    income: "वार्षिक आय",
    gender: "लिंग",
    caste: "जाति",
    region: "क्षेत्र",
    occupation: "पेशा",
    state: "राज्य",
    overall: "सभी राज्य",
    male: "पुरुष",
    female: "महिला",
    general: "सामान्य",
    obc: "ओबीसी",
    sc: "एससी",
    st: "एसटी",
    urban: "शहरी",
    rural: "ग्रामीण",
    student: "छात्र",
    farmer: "किसान",
    employee: "कर्मचारी",
    unemployed: "बेरोजगार",
    get_schemes: "योजनाएँ देखें",
    results_title: "शीर्ष अनुशंसित योजनाएँ",
    match_score: "मिलान स्कोर",
    view_details: "विवरण देखें",
    benefits: "लाभ",
    process: "प्रक्रिया",
    documents: "दस्तावेज़",
    official_website: "आधिकारिक वेबसाइट",
    back: "वापस जाएं"
  },
  te: {
    site_title: "ప్రభుత్వ పథక సూచిక",
    brand_name: "ప్రభుత్వ పథక సూచిక",
    login: "లాగిన్",
    signup: "సైన్ అప్",
    logout: "లాగౌట్",
    home_heading: "మీకు సరిపోయే ప్రభుత్వ పథకాలను కనుగొనండి",
    home_subheading: "మెషిన్ లెర్నింగ్ ఆధారిత వ్యక్తిగత సూచనల కోసం లాగిన్ చేయండి లేదా ఖాతా సృష్టించండి.",
    email: "ఈమెయిల్",
    password: "పాస్‌వర్డ్",
    set_password: "పాస్‌వర్డ్ సెట్ చేయండి",
    name: "పేరు",
    dashboard_title: "మీ వివరాలను నమోదు చేయండి",
    age: "వయస్సు",
    income: "వార్షిక ఆదాయం",
    gender: "లింగం",
    caste: "వర్గం",
    region: "ప్రాంతం",
    occupation: "వృత్తి",
    state: "రాష్ట్రం",
    overall: "అన్ని రాష్ట్రాలు",
    male: "పురుషుడు",
    female: "మహిళ",
    general: "జనరల్",
    obc: "ఓబీసీ",
    sc: "ఎస్సీ",
    st: "ఎస్టీ",
    urban: "పట్టణ",
    rural: "గ్రామీణ",
    student: "విద్యార్థి",
    farmer: "రైతు",
    employee: "ఉద్యోగి",
    unemployed: "ఉద్యోగం లేని",
    get_schemes: "పథకాలు పొందండి",
    results_title: "అత్యుత్తమ సూచించిన పథకాలు",
    match_score: "మ్యాచ్ స్కోర్",
    view_details: "వివరాలు చూడండి",
    benefits: "లాభాలు",
    process: "ప్రక్రియ",
    documents: "పత్రాలు",
    official_website: "అధికారిక వెబ్‌సైట్",
    back: "వెనక్కి వెళ్లండి"
  }
};

function applyLanguage(lang) {
  const dictionary = translations[lang] || translations.en;

  document.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.getAttribute("data-i18n");
    if (dictionary[key]) {
      node.textContent = dictionary[key];
    }
  });

  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    const key = node.getAttribute("data-i18n-placeholder");
    if (dictionary[key]) {
      node.setAttribute("placeholder", dictionary[key]);
    }
  });

  const titleNode = document.querySelector("title[data-i18n]");
  if (titleNode && dictionary[titleNode.dataset.i18n]) {
    document.title = dictionary[titleNode.dataset.i18n];
  }

  localStorage.setItem("ui_lang", lang);
  updateSchemeContent(lang);
  updateSchemeNames(lang);
}

function renderBulletList(listId, items) {
  const list = document.getElementById(listId);
  if (!list || !Array.isArray(items)) {
    return;
  }

  list.innerHTML = "";
  items.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    list.appendChild(li);
  });
}

async function updateSchemeContent(lang) {
  const card = document.getElementById("schemeDetailsCard");
  if (!card) {
    return;
  }

  const slug = card.dataset.schemeSlug;
  if (!slug) {
    return;
  }

  try {
    const response = await fetch(`/api/scheme/${encodeURIComponent(slug)}/content?lang=${encodeURIComponent(lang)}`);
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    const schemeTitle = document.getElementById("schemeNameTitle");
    if (schemeTitle && data.scheme_name) {
      schemeTitle.textContent = data.scheme_name;
    }
    renderBulletList("benefitsList", data.benefits);
    renderBulletList("processList", data.process);
    renderBulletList("documentsList", data.documents);
  } catch (_) {
    // Keep original content if translation API fails.
  }
}

async function updateSchemeNames(lang) {
  const nodes = Array.from(document.querySelectorAll(".scheme-name[data-scheme-slug]"));
  if (!nodes.length) {
    return;
  }

  const slugs = nodes
    .map((node) => node.dataset.schemeSlug)
    .filter(Boolean);
  if (!slugs.length) {
    return;
  }

  try {
    const response = await fetch(
      `/api/schemes/names?lang=${encodeURIComponent(lang)}&slugs=${encodeURIComponent(slugs.join(","))}`
    );
    if (!response.ok) {
      return;
    }

    const data = await response.json();
    const names = data.names || {};
    nodes.forEach((node) => {
      const slug = node.dataset.schemeSlug;
      if (slug && names[slug]) {
        node.textContent = names[slug];
      }
    });
  } catch (_) {
    // Keep original names if translation API fails.
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const selector = document.getElementById("languageSelector");
  const saved = localStorage.getItem("ui_lang") || "en";

  if (selector) {
    selector.value = saved;
    selector.addEventListener("change", (e) => applyLanguage(e.target.value));
  }

  applyLanguage(saved);
});
