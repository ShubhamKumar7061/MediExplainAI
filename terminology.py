"""Curated bilingual medical glossary shared by NER, lab extraction and fallback mode.

These are general educational definitions. They never interpret a person's result.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    name: str
    category: str
    aliases: tuple      # matched ignoring case
    abbreviations: tuple  # matched case-sensitively
    en: str
    hi: str
    purpose_en: str
    purpose_hi: str
    is_lab: bool = False


def _t(name, category, aliases, abbr, en, hi, pen, phi, lab=False):
    split = lambda s: tuple(x for x in s.split("|") if x)
    return Term(name, category, split(aliases), split(abbr), en, hi, pen, phi, lab)


BLOOD, CHEM, VIT, HORM, COND, ORGAN = (
    "Blood count", "Blood chemistry", "Vitamin / mineral", "Hormone", "Condition", "Organ")

TERMS = [
    # ---- Blood count -------------------------------------------------------
    _t("Hemoglobin", BLOOD, "hemoglobin|haemoglobin", "Hb|HGB|Hgb",
       "The protein inside red blood cells that carries oxygen around the body.",
       "लाल रक्त कोशिकाओं में मौजूद प्रोटीन जो पूरे शरीर में ऑक्सीजन पहुँचाता है।",
       "Helps assess the blood's ability to carry oxygen.",
       "खून की ऑक्सीजन ले जाने की क्षमता जाँचने में मदद करता है।", True),
    _t("RBC", BLOOD, "red blood cell count|red blood cells|red blood cell|rbc count|total rbc count", "RBC",
       "Red blood cells, which carry oxygen from the lungs to the body.",
       "लाल रक्त कोशिकाएँ, जो फेफड़ों से शरीर तक ऑक्सीजन ले जाती हैं।",
       "Counted as part of a complete blood count.",
       "इसकी गिनती कम्प्लीट ब्लड काउंट (CBC) जाँच में होती है।", True),
    _t("WBC", BLOOD, "white blood cell count|white blood cells|white blood cell|wbc count|total leucocyte count|total leukocyte count",
       "WBC|TLC",
       "White blood cells, which are part of the body's defence against infection.",
       "श्वेत रक्त कोशिकाएँ, जो संक्रमण से शरीर की रक्षा करने वाली प्रणाली का हिस्सा हैं।",
       "Gives information about the immune system.",
       "रोग-प्रतिरोधक प्रणाली के बारे में जानकारी देता है।", True),
    _t("Platelets", BLOOD, "platelets|platelet|platelet count", "PLT",
       "Small blood cell fragments that help blood clot and stop bleeding.",
       "खून के छोटे कण जो रक्त का थक्का बनाने और खून बहना रोकने में मदद करते हैं।",
       "Gives information about the blood's clotting ability.",
       "खून के थक्का बनने की क्षमता के बारे में जानकारी देता है।", True),
    _t("Hematocrit", BLOOD, "hematocrit|haematocrit|packed cell volume", "HCT|PCV",
       "The share of your blood volume that is made up of red blood cells.",
       "खून की कुल मात्रा में लाल रक्त कोशिकाओं का हिस्सा।",
       "Read together with hemoglobin and RBC count.",
       "इसे हीमोग्लोबिन और RBC के साथ देखा जाता है।", True),
    _t("MCV", BLOOD, "mean corpuscular volume", "MCV",
       "The average size of a red blood cell.", "एक लाल रक्त कोशिका का औसत आकार।",
       "Helps describe the type of red blood cells.", "लाल रक्त कोशिकाओं का प्रकार समझने में मदद करता है।", True),
    _t("MCH", BLOOD, "mean corpuscular hemoglobin|mean corpuscular haemoglobin", "MCH",
       "The average amount of hemoglobin in one red blood cell.",
       "एक लाल रक्त कोशिका में हीमोग्लोबिन की औसत मात्रा।",
       "Read together with other red cell measures.", "इसे लाल कोशिकाओं की अन्य जाँचों के साथ देखा जाता है।", True),
    _t("MCHC", BLOOD, "mean corpuscular hemoglobin concentration|mean corpuscular haemoglobin concentration", "MCHC",
       "The average concentration of hemoglobin inside red blood cells.",
       "लाल रक्त कोशिकाओं के अंदर हीमोग्लोबिन की औसत सांद्रता।",
       "Read together with other red cell measures.", "इसे लाल कोशिकाओं की अन्य जाँचों के साथ देखा जाता है।", True),
    _t("ESR", BLOOD, "erythrocyte sedimentation rate", "ESR",
       "How quickly red blood cells settle in a test tube.",
       "टेस्ट ट्यूब में लाल रक्त कोशिकाएँ कितनी तेज़ी से नीचे बैठती हैं।",
       "A general, non-specific marker of inflammation.", "सूजन (इन्फ्लेमेशन) का एक सामान्य संकेतक।", True),
    # ---- Blood chemistry ---------------------------------------------------
    _t("HbA1c", CHEM, "hba1c|hbalc|hemoglobin a1c|haemoglobin a1c|glycated hemoglobin|glycated haemoglobin|glycosylated hemoglobin|glycosylated haemoglobin", "A1C|A1c",
       "Hemoglobin with sugar attached; it reflects average blood sugar over about 2 to 3 months.",
       "शुगर से जुड़ा हीमोग्लोबिन; यह पिछले लगभग 2–3 महीनों की औसत ब्लड शुगर दिखाता है।",
       "Used to look at longer-term blood sugar levels.", "लंबी अवधि की ब्लड शुगर देखने के लिए।", True),
    _t("Glucose", CHEM,
       "glucose|blood glucose|fasting glucose|fasting blood glucose|fasting plasma glucose|blood sugar|fasting blood sugar|random blood sugar|post prandial blood sugar|postprandial glucose",
       "FBS|FBG|RBS|PPBS",
       "A sugar in the blood that is the body's main source of energy.",
       "खून में मौजूद शर्करा, जो शरीर की ऊर्जा का मुख्य स्रोत है।",
       "Used to look at how the body handles sugar. Fasting status matters.",
       "शरीर शुगर को कैसे संभालता है, यह देखने के लिए। खाली पेट होना या न होना महत्वपूर्ण है।", True),
    _t("Total Cholesterol", CHEM, "total cholesterol|serum cholesterol|cholesterol", "",
       "A fat-like substance in the blood that the body needs to build cells.",
       "खून में पाया जाने वाला वसा जैसा पदार्थ, जिसकी शरीर को कोशिकाएँ बनाने के लिए ज़रूरत होती है।",
       "Part of a lipid profile, used in heart health assessment.",
       "लिपिड प्रोफ़ाइल का हिस्सा; हृदय स्वास्थ्य के आकलन में उपयोगी।", True),
    _t("HDL Cholesterol", CHEM, "hdl cholesterol|hdl-cholesterol|hdl-c|high density lipoprotein", "HDL",
       "Often called 'good' cholesterol; it helps carry cholesterol away from blood vessels.",
       "इसे अक्सर 'अच्छा' कोलेस्ट्रॉल कहते हैं; यह रक्त वाहिकाओं से कोलेस्ट्रॉल हटाने में मदद करता है।",
       "Part of a lipid profile.", "लिपिड प्रोफ़ाइल का हिस्सा।", True),
    _t("LDL Cholesterol", CHEM, "ldl cholesterol|ldl-cholesterol|ldl-c|low density lipoprotein", "LDL",
       "Often called 'bad' cholesterol; it can build up inside blood vessel walls.",
       "इसे अक्सर 'खराब' कोलेस्ट्रॉल कहते हैं; यह रक्त वाहिकाओं की दीवारों में जमा हो सकता है।",
       "Part of a lipid profile.", "लिपिड प्रोफ़ाइल का हिस्सा।", True),
    _t("Triglycerides", CHEM, "triglycerides|triglyceride|serum triglycerides", "TG",
       "A common type of fat in the blood that stores extra energy.",
       "खून में पाया जाने वाला एक आम प्रकार का फैट, जो अतिरिक्त ऊर्जा जमा करता है।",
       "Part of a lipid profile.", "लिपिड प्रोफ़ाइल का हिस्सा।", True),
    _t("Creatinine", CHEM, "creatinine|serum creatinine", "",
       "A waste product from muscle activity that the kidneys filter out.",
       "मांसपेशियों की गतिविधि से बनने वाला अपशिष्ट पदार्थ, जिसे किडनी छानकर बाहर निकालती है।",
       "Used in checking kidney function.", "किडनी के कामकाज की जाँच में उपयोग होता है।", True),
    _t("Blood Urea Nitrogen", CHEM, "blood urea nitrogen", "BUN",
       "The amount of nitrogen in the blood that comes from urea, a waste product.",
       "खून में यूरिया (एक अपशिष्ट पदार्थ) से आने वाली नाइट्रोजन की मात्रा।",
       "Used in checking kidney function.", "किडनी के कामकाज की जाँच में उपयोग होता है।", True),
    _t("Urea", CHEM, "urea|blood urea|serum urea", "",
       "A waste product made when the body breaks down protein; the kidneys remove it.",
       "प्रोटीन के टूटने से बनने वाला अपशिष्ट पदार्थ, जिसे किडनी बाहर निकालती है।",
       "Used in checking kidney function.", "किडनी के कामकाज की जाँच में उपयोग होता है।", True),
    _t("Uric Acid", CHEM, "uric acid|serum uric acid", "",
       "A waste product made when the body breaks down substances called purines.",
       "प्यूरीन नामक पदार्थों के टूटने से बनने वाला अपशिष्ट पदार्थ।",
       "Measured to see how much uric acid is in the blood.", "खून में यूरिक एसिड की मात्रा देखने के लिए।", True),
    _t("Bilirubin", CHEM, "total bilirubin|bilirubin|serum bilirubin|bilirubin total", "",
       "A yellow substance made when old red blood cells break down; the liver processes it.",
       "पुरानी लाल रक्त कोशिकाओं के टूटने से बनने वाला पीला पदार्थ, जिसे लिवर संसाधित करता है।",
       "Used in checking liver function.", "लिवर के कामकाज की जाँच में उपयोग होता है।", True),
    _t("ALT (SGPT)", CHEM, "alanine aminotransferase|alt (sgpt)|sgpt (alt)", "ALT|SGPT",
       "An enzyme found mainly in the liver.", "मुख्य रूप से लिवर में पाया जाने वाला एंज़ाइम।",
       "Part of liver function tests.", "लिवर फंक्शन टेस्ट का हिस्सा।", True),
    _t("AST (SGOT)", CHEM, "aspartate aminotransferase|ast (sgot)|sgot (ast)", "AST|SGOT",
       "An enzyme found in the liver, heart and muscles.", "लिवर, हृदय और मांसपेशियों में पाया जाने वाला एंज़ाइम।",
       "Part of liver function tests.", "लिवर फंक्शन टेस्ट का हिस्सा।", True),
    _t("Sodium", CHEM, "sodium|serum sodium", "",
       "A mineral that helps control fluid balance and nerve function.",
       "एक खनिज जो शरीर में पानी का संतुलन और नसों का काम नियंत्रित करने में मदद करता है।",
       "Part of electrolyte testing.", "इलेक्ट्रोलाइट जाँच का हिस्सा।", True),
    _t("Potassium", CHEM, "potassium|serum potassium", "",
       "A mineral important for heart rhythm and muscle function.",
       "हृदय की धड़कन और मांसपेशियों के काम के लिए महत्वपूर्ण खनिज।",
       "Part of electrolyte testing.", "इलेक्ट्रोलाइट जाँच का हिस्सा।", True),
    # ---- Vitamins, minerals, hormones --------------------------------------
    _t("Vitamin D", VIT, "vitamin d|vitamin d3|25-hydroxy vitamin d|25-oh vitamin d|vitamin d (25-oh)|vitamin d total|vitamin d, 25-hydroxy|25-hydroxyvitamin d|25-hydroxy vitamin d|25 hydroxy vitamin d", "",
       "A vitamin that helps the body absorb calcium and keep bones healthy.",
       "एक विटामिन जो शरीर को कैल्शियम सोखने और हड्डियाँ स्वस्थ रखने में मदद करता है।",
       "Measured to check vitamin D levels.", "विटामिन D का स्तर जाँचने के लिए।", True),
    _t("Vitamin B12", VIT, "vitamin b12|vitamin b-12|cobalamin", "",
       "A vitamin needed for healthy nerves and for making red blood cells.",
       "स्वस्थ नसों और लाल रक्त कोशिकाएँ बनाने के लिए ज़रूरी विटामिन।",
       "Measured to check vitamin B12 levels.", "विटामिन B12 का स्तर जाँचने के लिए।", True),
    _t("Calcium", VIT, "calcium|serum calcium", "",
       "A mineral needed for bones, muscles and nerves.", "हड्डियों, मांसपेशियों और नसों के लिए ज़रूरी खनिज।",
       "Measured to check blood calcium level.", "खून में कैल्शियम का स्तर जाँचने के लिए।", True),
    _t("Iron", VIT, "serum iron|iron", "",
       "A mineral the body uses to make hemoglobin.", "एक खनिज जिससे शरीर हीमोग्लोबिन बनाता है।",
       "Used in checking the body's iron status.", "शरीर में आयरन की स्थिति जाँचने के लिए।", True),
    _t("Ferritin", VIT, "ferritin|serum ferritin", "",
       "A protein that stores iron in the body.", "शरीर में आयरन जमा रखने वाला प्रोटीन।",
       "Gives information about iron stores.", "आयरन के भंडार के बारे में जानकारी देता है।", True),
    _t("TSH", HORM, "thyroid stimulating hormone|thyroid-stimulating hormone", "TSH",
       "A hormone from the pituitary gland that tells the thyroid how much hormone to make.",
       "पिट्यूटरी ग्रंथि का हार्मोन, जो थायरॉइड को बताता है कि कितना हार्मोन बनाना है।",
       "Used in checking thyroid function.", "थायरॉइड के कामकाज की जाँच में उपयोग होता है।", True),
    # ---- Conditions ---------------------------------------------------------
    _t("Diabetes", COND, "diabetes|diabetes mellitus|diabetic", "",
       "A long-term condition in which blood sugar stays higher than it should.",
       "एक लंबी अवधि की स्थिति जिसमें ब्लड शुगर सामान्य से अधिक बनी रहती है।",
       "Only a doctor can diagnose it, using suitable tests and history.",
       "इसका निदान केवल डॉक्टर उचित जाँच और इतिहास के आधार पर कर सकते हैं।"),
    _t("Prediabetes", COND, "prediabetes|pre-diabetes|prediabetic", "",
       "A term for blood sugar that is raised but not in the diabetes range.",
       "वह स्थिति जिसमें ब्लड शुगर बढ़ी हो पर डायबिटीज़ की सीमा तक न पहुँची हो।",
       "Only a doctor can decide whether it applies.", "यह लागू होता है या नहीं, यह डॉक्टर तय करते हैं।"),
    _t("Anemia", COND, "anemia|anaemia|anemic|anaemic", "",
       "A condition in which there is not enough healthy hemoglobin or red blood cells.",
       "ऐसी स्थिति जिसमें स्वस्थ हीमोग्लोबिन या लाल रक्त कोशिकाओं की कमी होती है।",
       "A doctor finds the cause using history and tests.", "डॉक्टर इतिहास और जाँच से कारण पता करते हैं।"),
    _t("Hypertension", COND, "hypertension|high blood pressure|hypertensive", "HTN",
       "Blood pressure that stays high over time.", "लंबे समय तक रक्तचाप (ब्लड प्रेशर) का अधिक रहना।",
       "Confirmed by repeated blood pressure measurements.", "बार-बार ब्लड प्रेशर मापकर पुष्टि की जाती है।"),
    _t("Hypothyroidism", COND, "hypothyroidism|hypothyroid", "",
       "A condition in which the thyroid gland makes too little hormone.",
       "ऐसी स्थिति जिसमें थायरॉइड ग्रंथि कम हार्मोन बनाती है।",
       "A doctor assesses it with thyroid tests and symptoms.", "डॉक्टर थायरॉइड जाँच और लक्षणों से आकलन करते हैं।"),
    _t("Hyperlipidemia", COND, "hyperlipidemia|hyperlipidaemia|dyslipidemia|dyslipidaemia", "",
       "Unhealthy levels of fats such as cholesterol or triglycerides in the blood.",
       "खून में कोलेस्ट्रॉल या ट्राइग्लिसराइड जैसे फैट का असंतुलित स्तर।",
       "Assessed with a lipid profile and overall health risk.", "लिपिड प्रोफ़ाइल और समग्र जोखिम से आकलन।"),
    # ---- Organs ---------------------------------------------------------------
    _t("Kidney", ORGAN, "kidney|kidneys|renal", "",
       "One of two organs that filter waste and extra water from the blood.",
       "दो अंगों में से एक, जो खून से अपशिष्ट और अतिरिक्त पानी छानते हैं।",
       "Kidney tests show how well filtering is working.", "किडनी जाँच से पता चलता है कि छानने का काम कैसा है।"),
    _t("Liver", ORGAN, "liver|hepatic", "",
       "A large organ that processes nutrients and clears harmful substances.",
       "एक बड़ा अंग जो पोषक तत्वों को संसाधित करता है और हानिकारक पदार्थ साफ़ करता है।",
       "Liver tests give information about liver health.", "लिवर जाँच से लिवर के स्वास्थ्य की जानकारी मिलती है।"),
    _t("Heart", ORGAN, "heart|cardiac", "",
       "The muscular organ that pumps blood around the body.", "मांसपेशियों से बना अंग जो पूरे शरीर में खून पंप करता है।",
       "Heart health is assessed using several kinds of information.",
       "हृदय स्वास्थ्य का आकलन कई तरह की जानकारी से होता है।"),
    _t("Thyroid", ORGAN, "thyroid", "",
       "A gland in the neck that makes hormones controlling the body's energy use.",
       "गर्दन में स्थित ग्रंथि, जो शरीर की ऊर्जा के उपयोग को नियंत्रित करने वाले हार्मोन बनाती है।",
       "Thyroid tests show how the gland is working.", "थायरॉइड जाँच से ग्रंथि का कामकाज पता चलता है।"),
]

BY_NAME = {t.name: t for t in TERMS}


def lookup(text):
    """Return the glossary term mentioned in `text` (longest alias wins), or None."""
    from modules.medical_ner import find_spans  # local import avoids a cycle
    spans = find_spans(text) or find_spans(text.lower())
    if not spans:
        words = {w.strip("?.,!").lower() for w in text.split()}
        for term in TERMS:  # lets users type "hb" or "tsh" in lower case
            if words & {a.lower() for a in term.abbreviations}:
                return term
        return None
    best = max(spans, key=lambda s: s[1] - s[0])
    return BY_NAME[best[2]]
