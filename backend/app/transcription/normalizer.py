"""
Script normalization and transliteration pipeline for Hindi, Hinglish, Urdu, and Indian languages.
Converts Romanized Hindi / Hinglish and unintended Perso-Arabic / Urdu script into proper Devanagari
or Code-Mixed output while preserving genuine English vocabulary, technical terms, proper nouns, and numbers.
"""

import re
import os
import sqlite3
from functools import lru_cache
from typing import List, Set, Optional, Dict
from indic_transliteration import sanscript

# Common English stopwords and technical vocabulary to preserve in Latin script during code-mixed transcription
COMMON_ENGLISH_WORDS: Set[str] = {
    # Pronouns, auxiliaries & function words
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them",
    "my", "your", "his", "their", "our", "mine", "yours", "theirs", "ours",
    "the", "a", "an", "this", "that", "these", "those", "is", "am", "are", "was", "were",
    "be", "been", "being", "have", "has", "had", "do", "does", "did", "done",
    "will", "would", "shall", "should", "may", "might", "can", "could", "must",
    "to", "of", "in", "for", "on", "with", "at", "by", "from", "up", "about", "into", "over", "after",
    # Technical & YouTube documentary vocabulary
    "investigators", "investigator", "investigation", "police", "detective", "cbi", "fbi",
    "transactions", "transaction", "bank", "account", "money", "record", "records",
    "financial", "finance", "stock", "market", "scam", "fraud", "case", "file", "court",
    "evidence", "proof", "pattern", "data", "report", "system", "trace", "tracing",
    "digital", "online", "computer", "phone", "mobile", "call", "message", "email",
    "location", "target", "agent", "operation", "mission", "secret", "project",
    "video", "audio", "youtube", "channel", "camera", "footage", "photo", "image",
    "minister", "prime", "government", "agency", "officer", "team", "network",
    "passport", "airport", "flight", "visa", "international", "company", "business",
    "ceo", "director", "manager", "meeting", "deal", "contract", "cash", "crore", "lakh",
    "satellite", "radar", "antarctic", "glacier", "mountain", "science", "research",
    "suv", "car", "dark", "clothes", "public", "schedule", "incident", "isolated",
    "security", "guard", "event", "attend", "main", "building", "disagreements", "employee"
}

# Common Hindi romanized words mapping for high-accuracy phonetic transliteration
HINDI_ROMAN_DICT = {
    "aur": "और",
    "ke": "के",
    "ki": "की",
    "ko": "को",
    "ka": "का",
    "se": "से",
    "me": "में",
    "mein": "में",
    "par": "पर",
    "hai": "है",
    "hain": "हैं",
    "tha": "था",
    "the": "थे",
    "thi": "थी",
    "thay": "थे",
    "ek": "एक",
    "do": "दो",
    "teen": "तीन",
    "chaar": "चार",
    "paanch": "पाँच",
    "kya": "क्या",
    "kyu": "क्यों",
    "kyon": "क्यों",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "na": "न",
    "ne": "ने",
    "nae": "ने",
    "yeh": "यह",
    "ye": "ये",
    "woh": "वह",
    "wo": "वो",
    "unhe": "उन्हें",
    "unhee": "उन्हें",
    "unko": "उनको",
    "use": "उसे",
    "usne": "उसने",
    "isne": "इसने",
    "unhone": "उन्होंने",
    "inhone": "इन्होंने",
    "aaj": "आज",
    "kal": "कल",
    "ab": "अब",
    "jab": "जब",
    "tab": "तब",
    "kab": "कब",
    "kaise": "कैसे",
    "kaisa": "कैसा",
    "kaisi": "कैसी",
    "aise": "ऐसे",
    "aisa": "ऐसा",
    "aisi": "ऐसी",
    "jaise": "जैसे",
    "jaisa": "जैसा",
    "jaisi": "जैसी",
    "waise": "वैसे",
    "waisa": "वैसा",
    "waisi": "वैसी",
    "tera": "तेरा",
    "teri": "तेरी",
    "tere": "तेरे",
    "suna": "सुना",
    "sunna": "सुनना",
    "sunne": "सुनने",
    "dost": "दोस्त",
    "doston": "दोस्तों",
    "baad": "बाद",
    "pehle": "पहले",
    "saath": "साथ",
    "liye": "लिए",
    "karna": "करना",
    "karte": "करते",
    "karta": "करता",
    "karti": "करती",
    "kiya": "किया",
    "kia": "किया",
    "gaya": "गया",
    "gaye": "गए",
    "gayi": "गई",
    "raha": "रहा",
    "rahe": "रहे",
    "rahi": "रही",
    "mila": "मिला",
    "mile": "मिले",
    "mili": "मिली",
    "dekh": "देख",
    "dekha": "देखा",
    "dekhe": "देखे",
    "jaanch": "जाँच",
    "janch": "जाँच",
    "pata": "पता",
    "chal": "चल",
    "chala": "चला",
    "chale": "चले",
    "shuru": "शुरू",
    "khatam": "खत्म",
    "bhi": "भी",
    "toh": "तो",
    "to": "तो",
    "lekin": "लेकिन",
    "magar": "मगर",
    "parantu": "परन्तु",
    "agar": "अगर",
    "kyunki": "क्योंकि",
    "isliye": "इसलिए",
    "bahut": "बहुत",
    "bohot": "बहुत",
    "jyada": "ज्यादा",
    "zyada": "ज्यादा",
    "kam": "कम",
    "bada": "बड़ा",
    "chhota": "छोटा",
    "accha": "अच्छा",
    "acha": "अच्छा",
    "theek": "ठीक",
    "sahi": "सही",
    "galat": "गलत",
    "kuch": "कुछ",
    "koi": "कोई",
    "sab": "सब",
    "sabhi": "सभी",
    "log": "लोग",
    "samay": "समय",
    "waqt": "वक्त",
    "vakt": "वक्त",
    "saal": "साल",
    "din": "दिन",
    "raat": "रात",
    "subah": "सुबह",
    "shaam": "शाम",
    "desh": "देश",
    "bharat": "भारत",
    "duniya": "दुनिया",
    "police": "पुलिस",
    "namaste": "नमस्ते",
    "dhanyawad": "धन्यवाद",
    "shukriya": "शुक्रिया",
    "mumbai": "मुंबई",
    "delhi": "दिल्ली",
    "dilli": "दिल्ली",
    "india": "इंडिया",
    "aadmi": "आदमी",
    "zindagi": "ज़िंदगी",
    "zindagiyan": "ज़िंदगियां",
    "shehar": "शहर",
    "shahar": "शहर",
    "hazaaron": "हज़ारों",
    "hazar": "हज़ार",
    "pehchaan": "पहचान",
    "mehnat": "मेहनत",
    "daulat": "दौलत",
    "raaz": "राज़",
    "raazon": "राज़ों",
    "khamoshi": "खामोशी",
    "chhupate": "छुपाते",
    "chhupa": "छुपा",
    "chhupaye": "छुपाए",
    "saamne": "सामने",
    "samne": "सामने",
    "safal": "सफल",
    "bade": "बड़े",
    "tasveerein": "तस्वीरें",
    "tasveer": "तस्वीर",
    "chhapti": "छपती",
    "badal": "बदल",
    "jaata": "जाता",
    "jaati": "जाती",
    "jaate": "जाते",
    "doosri": "दूसरी",
    "dusri": "दूसरी",
    "doosra": "दूसरा",
    "doosre": "दूसरे",
    "saboot": "सबूत",
    "purani": "पुरानी",
    "purana": "पुराना",
    "purane": "पुराने",
    "likhi": "लिखी",
    "likha": "लिखा",
    "likhe": "लिखे",
    "samajh": "समझ",
    "samjha": "समझा",
    "khulne": "खुलने",
    "wala": "वाला",
    "wali": "वाली",
    "wale": "वाले",
    "ajeeb": "अजीब",
    "zikr": "ज़िक्र",
    "logon": "लोगों",
    "chuke": "चुके",
    "chuka": "चुका",
    "chuki": "चुकी",
    "saalon": "सालों",
    "laapata": "लापता",
    "aakhir": "आखिर",
    "kaun": "कौन",
    "pandrah": "पंद्रह",
    "umar": "उम्र",
    "umr": "उम्र",
    "jagah": "जगह",
    "alag": "अलग",
    "kaam": "काम",
    "bilkul": "बिल्कुल",
    "saaf": "साफ़",
    "nuksaan": "नुकसान",
    "pahucha": "पहुंचा",
    "sake": "सके",
    "sakta": "सकता",
    "sakti": "सकती",
    "sakte": "सकते",
    "beti": "बेटी",
    "beta": "बेटा",
    "padhai": "पढ़ाई",
    "mahino": "महीनों",
    "mahine": "महीने",
    "kagazon": "कागज़ों",
    "paisa": "पैसा",
    "paise": "पैसे",
    "ghanton": "घंटों",
    "ghante": "घंटे",
    "shakhs": "शख्स",
    "dono": "दोनों",
    "milkar": "मिलकर",
    "achanak": "अचानक",
    "gayab": "गायब",
    "chhod": "छोड़",
    "chhoda": "छोड़ा",
    "phir": "फिर",
    "beech": "बीच",
    "mutabik": "मुताबिक",
    "band": "बंद",
    "chahta": "चाहता",
    "chahti": "चाहती",
    "taiyaar": "तैयार",
    "maujood": "मौजूद",
    "teesra": "तीसरा",
    "teesri": "तीसरी",
    "chehra": "चेहरा",
    "yahin": "यहीं",
    "wahin": "वहीं",
    "liya": "लिया",
    "diya": "दिया",
    "diye": "दिए",
    "kheenchne": "खींचने",
    "kaafi": "काफ़ी",
    "kareeb": "करीब",
    "bajkar": "बजकर",
    "seedha": "सीधा",
    "andar": "अंदर",
    "bahar": "बाहर",
    "der": "देर",
    "behad": "बेहद",
    "kahani": "कहानी",
    "aawaaz": "आवाज़",
    "awaaz": "आवाज़",
    "faisla": "फैसला",
    "intezar": "इंतज़ार",
    "intezaar": "इंतज़ार",
    "sach": "सच",
    "hoga": "होगा",
    "hogi": "होगी",
    "honge": "होंगे",
    "hota": "होता",
    "hoti": "होती",
    "hote": "होते",
    "chahiye": "चाहिए",
    "kyun": "क्यों",
    "kahan": "कहां",
    "yahan": "यहां",
    "wahan": "वहां",
    "jahan": "जहां",
    "tabhi": "तभी",
    "wahi": "वही",
    "yahi": "यही",
    "kisi": "किसी",
    "jiski": "जिसकी",
    "jiska": "जिसका",
    "jiske": "जिसके",
    "iski": "इसकी",
    "iska": "इसका",
    "iske": "इसके",
    "uski": "उसकी",
    "uska": "उसका",
    "uske": "उसके",
    "unki": "उनकी",
    "unka": "उनका",
    "unke": "उनके",
    "apna": "अपना",
    "apni": "अपनी",
    "apne": "अपने",
    "mera": "मेरा",
    "meri": "मेरी",
    "mere": "मेरे",
    "hamara": "हमारा",
    "hamari": "हमारी",
    "hamare": "हमारे",
    "tumhara": "तुम्हारा",
    "tumhari": "तुम्हारी",
    "tumhe": "तुम्हें",
    "hum": "हम",
    "tum": "तुम",
    "aap": "आप",
    "main": "मैं",
    "humne": "हमने",
    "tumne": "तुमने",
    "jisne": "जिसने",
    "jinhone": "जिन्होंने",
    "wajah": "वजह",
    "tarah": "तरह",
    "baare": "बारे",
    "baat": "बात",
    "ghar": "घर",
    "paas": "पास",
    "upar": "ऊपर",
    "neeche": "नीचे",
    "aage": "आगे",
    "peeche": "पीछे",
    "kahin": "कहीं",
    "kabhi": "कभी",
    "abhi": "अभी",
    "sirf": "सिर्फ",
    "jabki": "जबकि",
    "taaki": "ताकि",
    "balki": "बल्कि",
    "shayad": "शायद",
    "dheere": "धीरे",
    "aaj": "आज",
    "kal": "कल",
    "hamesha": "हमेशा",
    "khaas": "खास",
    "poori": "पूरी",
    "poora": "पूरा",
    "poore": "पूरे",
    "puri": "पूरी",
    "pura": "पूरा",
    "pure": "पूरे",
    "banane": "बनाने",
    "bana": "बना",
    "bani": "बनी",
    "rakha": "रखा",
    "rakhi": "रखी",
    "rakhe": "रखे",
    "aaya": "आया",
    "aayi": "आई",
    "aaye": "आए",
    "aata": "आता",
    "aati": "आती",
    "aate": "आते",
    "lena": "लेना",
    "dena": "देना",
    "hona": "होना",
    "jaana": "जाना",
    "aana": "आना",
    "lagta": "लगता",
    "lagti": "लगती",
    "sunai": "सुनाई",
    "dikhayi": "दिखाई",
    "dikhai": "दिखाई",
    "bataya": "बताया",
    "bech": "बेच",
    "becha": "बेचा",
    "khud": "खुद",
    "sabse": "सबसे",
    "pehle": "पहले",
    "baad": "बाद",
    "chautha": "चौथा",
    "khaali": "खाली",
    "banda": "बंदा",
    "saath": "साथ",
    "haath": "हाथ",
    "is": "इस",
    "in": "इन",
    "un": "उन",
    "har": "हर",
    "hi": "ही",
    "kai": "कई",
    "mar": "मर",
    "ho": "हो",
    "hone": "होने",
    "hua": "हुआ",
    "hue": "हुए",
    "hui": "हुई",
    "jo": "जो",
    "haan": "हाँ",
    "aa": "आ",
    "baar": "बार",
    "ise": "इसे",
    "li": "ली",
    "mod": "मोड़",
    "nazar": "नज़र",
    "sa": "सा",
    "socha": "सोचा",
    "tak": "तक",
    "ya": "या",
    "us": "उस",
    "naam": "नाम",
    "naamon": "नामों",
    "kaamon": "कामों",
    "jinmein": "जिनमें",
    "unmein": "उनमें",
    "ismein": "इसमें",
    "usmein": "उसमें",
    "pichhle": "पिछले",
    "pichhli": "पिछली",
    "aakhri": "आखिरी",
    "agli": "अगली",
    "hafton": "हफ्तों",
    "teesre": "तीसरे",
    "chauthe": "चौथे",
    "samajhkar": "समझकर",
    "boojhkar": "बूझकर",
    "jaan": "जान",
    "dhoondh": "ढूंढ",
    "pahunch": "पहुंच",
    "pahuncha": "पहुंचा",
    "pahunchna": "पहुंचना",
    "pahunche": "पहुंचे",
    "sawaal": "सवाल",
    "sawaalon": "सवालों",
    "jawaab": "जवाब",
    "chhupakar": "छुपाकर",
    "chipki": "चिपकी",
    "chhipki": "चिपकी",
    "ghoom": "घूम",
    "dikhayi": "दिखाई",
    "deta": "देता",
    "deti": "देती",
    "dete": "देते",
    "poochta": "पूछता",
    "poochti": "पूछती",
    "kamate": "कमाते",
    "chalati": "चलाती",
    "karti": "करती",
    "gine": "गिने",
    "nikal": "निकल",
    "chhodne": "छोड़ने",
    "bani": "बनी",
    "bane": "बने",
    "bata": "बता",
    "bachane": "बचाने",
    "inkaar": "इनकार",
    "ulta": "उल्टा",
    "baaki": "बाकी",
    "vikram": "विक्रम",
    "vikrant": "विक्रांत",
    "sethi": "सेठी",
    "meera": "मीरा",
    "armaan": "अरमान",
    "qureshi": "कुरैशी",
    "rhea": "रिया",
    "rao": "राव",
    "aakhiri": "आखिरी",
    "sabse": "सबसे",
    "saamne": "सामने"
}

# Urdu high-frequency lexicon for converting leaked Whisper Perso-Arabic text to Devanagari Hindi
URDU_WORDS_LEXICON = {
    'میں': 'मैं',
    'اور': 'और',
    'کے': 'के',
    'کی': 'की',
    'کو': 'को',
    'کا': 'का',
    'سے': 'से',
    'پر': 'पर',
    'ہے': 'है',
    'ہیں': 'हैं',
    'تھا': 'था',
    'تھے': 'थे',
    'تھی': 'थी',
    'ایک': 'एक',
    'دو': 'दो',
    'تین': 'तीन',
    'چار': 'चार',
    'پانچ': 'पाँच',
    'کیا': 'क्या',
    'کیوں': 'क्यों',
    'نہیں': 'नहीं',
    'نہ': 'न',
    'نے': 'ने',
    'یہ': 'यह',
    'وہ': 'वह',
    'انھیں': 'उन्हें',
    'انہیں': 'उन्हें',
    'انکو': 'उनको',
    'اسے': 'उसे',
    'اسنے': 'उसने',
    'اس': 'उस',
    'اسکے': 'उसके',
    'اسکی': 'उसकी',
    'انھوں': 'उन्होंने',
    'انہوں': 'उन्होंने',
    'آج': 'आज',
    'کل': 'कल',
    'اب': 'अब',
    'جب': 'जब',
    'تب': 'तब',
    'کب': 'कब',
    'کیسے': 'कैसे',
    'ایسے': 'ऐसे',
    'جیسے': 'जैसे',
    'بعد': 'बाद',
    'پہلے': 'पहले',
    'ساتھ': 'साथ',
    'لیے': 'लिए',
    'لئے': 'लिए',
    'کرنا': 'करना',
    'کرتے': 'करते',
    'کرتا': 'करता',
    'کرتی': 'करती',
    'کیا': 'किया',
    'گیا': 'गया',
    'گئے': 'गए',
    'گئی': 'गई',
    'رہا': 'रहा',
    'رہے': 'रहे',
    'رہی': 'रही',
    'ہوا': 'हुआ',
    'ہوئے': 'हुए',
    'ہوئی': 'हुई',
    'ہو': 'हो',
    'مل': 'मिल',
    'ملا': 'मिला',
    'ملے': 'मिले',
    'ملی': 'मिली',
    'دیکھ': 'देख',
    'دیکھا': 'देखा',
    'دیکھے': 'देखे',
    'پتہ': 'पता',
    'چل': 'चल',
    'چلا': 'चला',
    'چلے': 'चले',
    'شروع': 'शुरू',
    'ختم': 'खत्म',
    'بھی': 'भी',
    'تو': 'तो',
    'لیکن': 'लेकिन',
    'مگر': 'मगर',
    'اگر': 'अगर',
    'کیونکہ': 'क्योंकि',
    'اسلیے': 'इसलिए',
    'بہت': 'बहुत',
    'زیادہ': 'ज़्यादा',
    'کم': 'कम',
    'بڑا': 'बड़ा',
    'چھوٹا': 'छोटा',
    'اچھا': 'अच्छा',
    'ٹھیک': 'ठीक',
    'صحیح': 'सही',
    'غلط': 'गलत',
    'کچھ': 'कुछ',
    'کوئی': 'कोई',
    'سب': 'सब',
    'سبھی': 'सभी',
    'لوگ': 'लोग',
    'وقت': 'वक्त',
    'سال': 'साल',
    'سالوں': 'सालों',
    'دن': 'दिन',
    'رات': 'रात',
    'صبح': 'सुबह',
    'شام': 'शाम',
    'دیش': 'देश',
    'بھارت': 'भारत',
    'انڈیا': 'इंडिया',
    'دنیا': 'दुनिया',
    'پولیس': 'पुलिस',
    'پاسپورٹ': 'पासपोर्ट',
    'پاسپوٹ': 'पासपोर्ट',
    'ریکارڈز': 'रिकॉर्ड्स',
    'ریکٹس': 'रिकॉर्ड्स',
    'کمپنی': 'कंपनी',
    'بزنس': 'बिजनेस',
    'بیسنس': 'बिजनेस',
    'پارٹنر': 'पार्टनर',
    'پاتھنار': 'पार्टनर',
    'اچانک': 'अचानक',
    'پبلک': 'पब्लिक',
    'پبلك': 'पब्लिक',
    'لائف': 'लाइफ',
    'لائیف': 'लाइफ',
    'غائب': 'गायब',
    'گائب': 'गायब',
    'آفیشل': 'ऑफिशियल',
    'افیشل': 'ऑफिशियल',
    'ایکسپلینیشن': 'एक्सप्लेनेशन',
    'سکیورٹی': 'सिक्योरिटी',
    'گارڈ': 'गार्ड',
    'سادہ': 'सादा',
    'سمپل': 'सिंपल',
    'لوجسٹکس': 'लॉजिस्टिक्स',
    'لوگسٹکس': 'लॉजिस्टिक्स',
    'شیئر': 'शेयर',
    'شیر': 'शेयर',
    'بیچ': 'बेच',
    'چھوڑ': 'छोड़',
    'ارمان': 'अरमान',
    'عرمان': 'अरमान',
    'ارمن': 'अरमान',
    'ریشی': 'ऋषि',
    'بھائی': 'भाई',
    'دونوں': 'दोनों',
    'بازار': 'बाज़ार',
    'بیٹھا': 'बैठा',
    'پہنے': 'पहने',
    'پینے': 'पहने',
    'خود': 'खुद',
    'صرف': 'सिर्फ',
    'ادمی': 'आदमी',
    'آدمی': 'आदमी',
    'موجود': 'मौजूद',
    'چہرہ': 'चेहरा',
    'کبھی': 'कभी',
    'یہاں': 'यहाँ',
    'تک': 'तक',
    'کہ': 'कि',
    'آفس': 'ऑफिस',
    'بیسمنٹ': 'बेसमेंट',
    'پرائیویٹ': 'प्राइवेट',
    'کیمرہ': 'कैमरा',
    'نمبر': 'नंबर',
    'گاڑی': 'गाड़ी',
    'دھیان': 'ध्यान',
    'کھینچنے': 'खींचने',
    'قریب': 'करीब',
    'سڑک': 'सड़क',
    'پارک': 'पार्क',
    'اندر': 'अंदर',
    'دیر': 'देर',
    'سامنے': 'सामने',
    'آیا': 'आया',
    'چیک': 'चेक',
    'ہر': 'हर',
    'بار': 'बार',
    'مرکز': 'मरकज़',
    'جگہ': 'जगह',
    'دوسری': 'दूसरी',
    'ایسی': 'ऐसी',
    'ایسے': 'ऐसे',
    'ایسا': 'ऐसा',
    'کوشش': 'कोशिश',
    'شخص': 'शख्स',
    'ثبوت': 'सबूत',
    'بیان': 'बयान',
    'واقعہ': 'वाकया',
    'کاروبار': 'कारोबार'
}

# Urdu letter-by-letter transliteration map for characters not covered by lexicon
URDU_CHAR_MAP = {
    'آ': 'आ', 'ا': 'अ', 'ب': 'ब', 'پ': 'प', 'ت': 'त', 'ٹ': 'ट', 'ث': 'स',
    'ج': 'ज', 'چ': 'च', 'ح': 'ह', 'خ': 'ख़', 'د': 'द', 'ڈ': 'ड', 'ذ': 'ज़',
    'ر': 'र', 'ڑ': 'ड़', 'ز': 'ज़', 'ژ': 'ज़', 'س': 'स', 'ش': 'श', 'ص': 'स',
    'ض': 'ज़', 'ط': 'त', 'ظ': 'ज़', 'ع': 'अ', 'غ': 'ग़', 'ف': 'फ़', 'ق': 'क़',
    'ک': 'क', 'گ': 'ग', 'ل': 'ल', 'م': 'म', 'ن': 'न', 'ں': 'ँ', 'و': 'व',
    'ہ': 'ह', 'ۂ': 'ह', 'ۃ': 'त', 'ھ': 'ह', 'ء': '', 'ی': 'य', 'ي': 'य',
    'ے': 'े', 'ئ': 'य', 'ۓ': 'े'
}

URDU_DIGRAPHS = [
    ('بھ', 'भ'), ('پھ', 'फ'), ('تھ', 'थ'), ('ٹھ', 'ठ'),
    ('جھ', 'झ'), ('چھ', 'छ'), ('دھ', 'ध'), ('ڈھ', 'ढ'),
    ('رھ', 'ढ़'), ('ڑھ', 'ढ़'), ('کھ', 'ख'), ('گھ', 'घ'),
    ('لھ', 'ल्ह'), ('مھ', 'म्ह'), ('نھ', 'न्ह'),
]

def is_devanagari(text: str) -> bool:
    """Returns True if the text contains Devanagari unicode characters."""
    return bool(re.search(r'[\u0900-\u097F]', text))

def contains_urdu_arabic(text: str) -> bool:
    """Returns True if the text contains Perso-Arabic or Urdu script characters."""
    return bool(re.search(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]', text))

def convert_urdu_to_devanagari(text: str) -> str:
    """
    Translates leaked Urdu / Perso-Arabic text to clean Hindi Devanagari script.
    Applies whole-word lexicon replacement first, then digraphs, then character mapping.
    """
    if not text or not contains_urdu_arabic(text):
        return text

    # Step 1: Lexicon substitutions (longest phrases first)
    for urdu_word, hi_word in sorted(URDU_WORDS_LEXICON.items(), key=lambda x: len(x[0]), reverse=True):
        pattern = re.compile(rf'(?<!\S){re.escape(urdu_word)}(?!\S)')
        text = pattern.sub(hi_word, text)

    # Step 2: Digraph replacements for aspirates (bh, th, kh, etc.)
    for urdu_dg, hi_char in URDU_DIGRAPHS:
        text = text.replace(urdu_dg, hi_char)

    # Step 3: Character-by-character mapping for any remaining Urdu characters
    out_chars = []
    for ch in text:
        if ch in URDU_CHAR_MAP:
            out_chars.append(URDU_CHAR_MAP[ch])
        else:
            out_chars.append(ch)

    result = "".join(out_chars)
    # Remove consecutive duplicate dandas or spaces
    result = re.sub(r'\s+', ' ', result)
    return result.strip()

try:
    import eng_to_ipa as _eng_to_ipa
    from eng_to_ipa import transcribe as _eng_transcribe
except Exception:
    _eng_to_ipa = None
    _eng_transcribe = None

# Preload CMU Pronouncing Dictionary SQLite table ONCE into RAM for O(1) microsecond lookups
_CMU_DICT_MAP: Optional[Dict[str, str]] = None

def _get_cmu_dict() -> Dict[str, str]:
    global _CMU_DICT_MAP
    if _CMU_DICT_MAP is not None:
        return _CMU_DICT_MAP
    loaded: Dict[str, str] = {}
    if _eng_to_ipa is not None:
        try:
            db_path = os.path.join(os.path.dirname(_eng_to_ipa.__file__), "resources", "CMU_dict.db")
            if os.path.exists(db_path):
                conn = sqlite3.connect(db_path)
                for w, ph in conn.execute("SELECT word, phonemes FROM dictionary;"):
                    if w not in loaded:
                        loaded[w] = ph
                conn.close()
        except Exception:
            pass
    _CMU_DICT_MAP = loaded
    return _CMU_DICT_MAP

AMBIGUOUS_HINDI_ENGLISH: Set[str] = {
    "do", "the", "main", "me", "to", "in", "par", "se", "use", "is", "he", "are", "no", "so", "be", "na", "us"
}

_HINDI_0_99 = [
    "शून्य", "एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस",
    "बीस", "इक्कीस", "बाइस", "तेइस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताइस", "अट्ठाइस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानबे", "बानबे", "तिरानबे", "चौरानबे", "पचानबे", "छियानबे", "सत्तानबे", "अट्ठानबे", "निन्यानबे",
]

_LATIN_LETTER_HI = {
    "A": "ए", "B": "बी", "C": "सी", "D": "डी", "E": "ई", "F": "एफ", "G": "जी",
    "H": "एच", "I": "आई", "J": "जे", "K": "के", "L": "एल", "M": "एम", "N": "एन",
    "O": "ओ", "P": "पी", "Q": "क्यू", "R": "आर", "S": "एस", "T": "टी", "U": "यू",
    "V": "वी", "W": "डब्ल्यू", "X": "एक्स", "Y": "वाई", "Z": "ज़ेड",
}

_COMMON_ACRONYMS_HI = {
    "AI": "ए आई", "SUV": "एस यू वी", "CBI": "सी बी आई", "FBI": "एफ बी आई",
    "CEO": "सी ई ओ", "TV": "टी वी", "IT": "आई टी", "USA": "यू एस ए",
    "UK": "यू के", "ID": "आई डी", "ATM": "ए टी एम", "PIN": "पिन",
    "SMS": "एस एम एस", "GDP": "जी डी पी", "ICU": "आई सी यू", "FIR": "एफ आई आर",
    "CID": "सी आई डी", "NASA": "नासा", "ISRO": "इसरो",
}


def number_to_hindi_words(num_str: str) -> str:
    """Converts integer or decimal digits cleanly into natural spoken Hindi Devanagari words."""
    try:
        s = num_str.replace(",", "").strip()
        if "." in s:
            parts = s.split(".", 1)
            left = number_to_hindi_words(parts[0]) if parts[0] else "शून्य"
            right_digits = " ".join(_HINDI_0_99[int(ch)] for ch in parts[1] if ch.isdigit())
            return f"{left} दशमलव {right_digits}".strip()
        n = int(s)
        if n < 0:
            return "माइनस " + number_to_hindi_words(str(-n))
        if n < 100:
            return _HINDI_0_99[n]
        if n < 1000:
            rem = n % 100
            return f"{_HINDI_0_99[n // 100]} सौ" + (f" {number_to_hindi_words(str(rem))}" if rem else "")
        if n < 100000:
            rem = n % 1000
            return f"{number_to_hindi_words(str(n // 1000))} हज़ार" + (f" {number_to_hindi_words(str(rem))}" if rem else "")
        if n < 10000000:
            rem = n % 100000
            return f"{number_to_hindi_words(str(n // 100000))} लाख" + (f" {number_to_hindi_words(str(rem))}" if rem else "")
        rem = n % 10000000
        return f"{number_to_hindi_words(str(n // 10000000))} करोड़" + (f" {number_to_hindi_words(str(rem))}" if rem else "")
    except Exception:
        return " ".join(_HINDI_0_99[int(c)] for c in num_str if c.isdigit())


def expand_hindi_numbers_and_acronyms(text: str) -> str:
    """Expands codes like V-17, years/numbers like 2009 / 17, and acronyms like AI/SUV into natural Hindi words so XTTS/Kokoro never crashes on num2words(lang='hi')."""
    if not text:
        return text

    # 1. Alphanumeric hyphenated/attached codes like V-17, G-20, AK-47, V17 (never match space-separated words like "in 2009")
    def _code_repl(m):
        letter_part = (m.group(1) or m.group(3)).upper()
        num_part = m.group(2) or m.group(4)
        letters_hi = " ".join(_LATIN_LETTER_HI.get(ch, ch) for ch in letter_part)
        return f"{letters_hi} {number_to_hindi_words(num_part)}"

    text = re.sub(r'\b(?:([A-Za-z]{1,3})-(\d{1,4})|([A-Za-z]{1,2})(\d{1,4}))\b', _code_repl, text)

    # 2. Genuine ALL-CAPS acronyms (AI, SUV, CBI, CEO, etc.) without touching capitalized English words (IF, THE, OPEN, NAME)
    def _acr_repl(m):
        w = m.group(0)
        if w in _COMMON_ACRONYMS_HI:
            return _COMMON_ACRONYMS_HI[w]
        wl = w.lower()
        if w.isupper() and 2 <= len(w) <= 4 and not is_english_word(wl) and wl not in HINDI_ROMAN_DICT:
            if all(c in _LATIN_LETTER_HI for c in w):
                return " ".join(_LATIN_LETTER_HI[c] for c in w)
        return w

    text = re.sub(r'\b[A-Z]{2,5}\b', _acr_repl, text)

    # 3. Percentages like 14%
    text = re.sub(r'(\d+(?:\.\d+)?)\s*%', lambda m: f"{number_to_hindi_words(m.group(1))} प्रतिशत", text)

    # 4. Remaining numbers (comma numbers, decimals, standalone digits)
    text = re.sub(r'\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b', lambda m: number_to_hindi_words(m.group(0)), text)
    text = re.sub(r'\b\d+(?:\.\d+)?\b', lambda m: number_to_hindi_words(m.group(0)), text)
    return text

@lru_cache(maxsize=16384)
def is_english_word(word: str) -> bool:
    """Checks offline CMU pronouncing dictionary + common English vocabulary in O(1) RAM."""
    w = word.lower()
    if w in COMMON_ENGLISH_WORDS:
        return True
    cmu = _get_cmu_dict()
    if cmu:
        return w in cmu
    if _eng_to_ipa is not None:
        try:
            return bool(_eng_to_ipa.isin_cmu(w))
        except Exception:
            pass
    return False

def is_hinglish_or_hindi_text(text: str) -> bool:
    """
    Accurately detects whether text is Hindi (Devanagari) or Romanized Hindi (Hinglish)
    versus pure English.
    """
    if not text or not text.strip():
        return False
    if is_devanagari(text):
        return True
    words = re.findall(r'[a-zA-Z]+', text.lower())
    if not words:
        return False
    strong_hindi_hits = sum(
        1 for w in words
        if w in HINDI_ROMAN_DICT and w not in AMBIGUOUS_HINDI_ENGLISH
    )
    if strong_hindi_hits >= 2:
        return True
    if len(words) <= 4 and strong_hindi_hits >= 1:
        return True
    return False

ENGLISH_LOANWORDS_HI = {
    "financial": "फाइनैंशियल",
    "record": "रिकॉर्ड",
    "records": "रिकॉर्ड्स",
    "office": "ऑफिस",
    "offices": "ऑफिसेज़",
    "isolated": "आइसोलेटेड",
    "secret": "सीक्रेट",
    "secrets": "सीक्रेट्स",
    "director": "डायरेक्टर",
    "directors": "डायरेक्टर्स",
    "company": "कंपनी",
    "companies": "कंपनीज़",
    "investigator": "इन्वेस्टिगेटर",
    "investigators": "इन्वेस्टिगेटर्स",
    "investigation": "इन्वेस्टिगेशन",
    "electricity": "इलेक्ट्रिसिटी",
    "consumption": "कन्ज़म्प्शन",
    "business": "बिज़नेस",
    "businessman": "बिज़नेसमैन",
    "industrialists": "इंडस्ट्रियलिस्ट्स",
    "charity": "चैरिटी",
    "event": "इवेंट",
    "events": "इवेंट्स",
    "newspapers": "न्यूज़पेपर्स",
    "newspaper": "न्यूज़पेपर",
    "identity": "आइडेंटिटी",
    "underground": "अंडरग्राउंड",
    "building": "बिल्डिंग",
    "locked": "लॉक्ड",
    "room": "रूम",
    "metal": "मेटल",
    "cabinet": "कैबिनेट",
    "black": "ब्लैक",
    "diary": "डायरी",
    "page": "पेज",
    "line": "लाइन",
    "meeting": "मीटिंग",
    "meetings": "मीटिंग्स",
    "transaction": "ट्रांज़ैक्शन",
    "transactions": "ट्रांज़ैक्शन्स",
    "powerful": "पावरफुल",
    "infrastructure": "इंफ्रास्ट्रक्चर",
    "network": "नेटवर्क",
    "evidence": "एविडेंस",
    "security": "सिक्योरिटी",
    "camera": "कैमरा",
    "data": "डेटा",
    "public": "पब्लिक",
    "private": "प्राइवेट",
    "schedule": "शेड्यूल",
    "location": "लोकेशन",
    "incident": "इंसिडेंट",
    "driver": "ड्राइवर",
    "clothes": "क्लोथ्स",
    "dark": "डार्क",
    "suit": "सूट",
    "basement": "बेसमेंट",
    "logistics": "लॉजिस्टिक्स",
    "partner": "पार्टनर",
    "official": "ऑफिशियल",
    "discrepancy": "डिस्क्रेपेंसी",
    "discrepancies": "डिस्क्रेपेंसीज़",
    "email": "ईमेल",
    "registration": "रजिस्ट्रेशन",
    "number": "नंबर",
    "restaurant": "रेस्टोरेंट",
    "highway": "हाईवे",
    "suv": "एसयूवी",
    "world": "वर्ल्ड",
    "mumbai": "मुंबई",
    "india": "इंडिया",
    "celebration": "सेलिब्रेशन",
    "document": "डॉक्यूमेंट",
    "documents": "डॉक्यूमेंट्स",
    "system": "सिस्टम",
    "report": "रिपोर्ट",
    "control": "कंट्रोल",
    "police": "पुलिस",
    "project": "प्रोजेक्ट",
    "file": "फाइल",
    "files": "फाइल्स",
    "account": "अकाउंट",
    "accounts": "अकाउंट्स",
}

_IPA_INDEP_V = {'ɑ': 'आ', 'æ': 'ऐ', 'ə': 'अ', 'ɛ': 'ए', 'ɪ': 'इ', 'i': 'ई', 'ɔ': 'ऑ', 'ʊ': 'उ', 'u': 'ऊ', 'ʌ': 'अ', 'a': 'आ'}
_IPA_MATRA_V = {'ɑ': 'ा', 'æ': 'ै', 'ə': '', 'ɛ': 'े', 'ɪ': 'ि', 'i': 'ी', 'ɔ': 'ॉ', 'ʊ': 'ु', 'u': 'ू', 'ʌ': '', 'a': 'ा'}
_IPA_DIPH = [('aɪ', 'आई', 'ाइ'), ('aʊ', 'आउ', 'ाउ'), ('eɪ', 'ए', 'े'), ('oʊ', 'ओ', 'ो'), ('ɔɪ', 'ऑय', 'ॉय')]
_IPA_CONS = {'b': 'ब', 'ʧ': 'च', 'd': 'ड', 'ð': 'द', 'f': 'फ', 'g': 'ग', 'h': 'ह', 'ʤ': 'ज', 'k': 'क', 'l': 'ल', 'm': 'म', 'n': 'न', 'ŋ': 'ंग', 'p': 'प', 'r': 'र', 's': 'स', 'ʃ': 'श', 't': 'ट', 'θ': 'थ', 'v': 'व', 'w': 'व', 'j': 'य', 'z': 'ज़', 'ʒ': 'ज़'}

@lru_cache(maxsize=16384)
def english_to_devanagari_ipa(word: str) -> Optional[str]:
    """Phonetic transliteration of English words into natural Hindi Devanagari via in-memory CMU IPA."""
    wl = word.lower()
    if wl in ENGLISH_LOANWORDS_HI:
        return ENGLISH_LOANWORDS_HI[wl]
    if _eng_to_ipa is None:
        return None
    try:
        cmu = _get_cmu_dict()
        if cmu and _eng_transcribe is not None:
            ph = cmu.get(wl)
            if not ph:
                return None
            p = _eng_transcribe.cmu_to_ipa([[ph]], stress_marking="both")[0][0]
        else:
            p = _eng_to_ipa.convert(wl)
        if not p or '*' in p:
            return None
        p = p.replace('ˈ', '').replace('ˌ', '').strip()
        res = []
        i = 0
        need_vowel = True
        while i < len(p):
            matched_diph = False
            for d, ind, mat in _IPA_DIPH:
                if p[i:i + len(d)] == d:
                    res.append(ind if need_vowel else mat)
                    i += len(d)
                    need_vowel = True
                    matched_diph = True
                    break
            if matched_diph:
                continue
            if p[i:i + 2] == 'ər' and (i + 2 >= len(p) or p[i + 2] in _IPA_CONS):
                res.append('अर' if need_vowel else 'र')
                i += 2
                need_vowel = False
                continue
            ch = p[i]
            if ch in _IPA_INDEP_V:
                res.append(_IPA_INDEP_V[ch] if need_vowel else _IPA_MATRA_V[ch])
                need_vowel = True
            elif ch in _IPA_CONS:
                if res and not need_vowel and i > 0 and p[i - 1] in _IPA_CONS:
                    res.append('्')
                res.append(_IPA_CONS[ch])
                need_vowel = False
            i += 1
        out = ''.join(res).replace('््', '्')
        return out if out else None
    except Exception:
        return None

def transliterate_word_to_devanagari(word: str) -> str:
    """Converts a single romanized Hindi word to accurate colloquial Devanagari."""
    w_lower = word.lower()
    if w_lower in HINDI_ROMAN_DICT:
        return HINDI_ROMAN_DICT[w_lower]
    
    # Colloquial Hinglish phonetic pre-normalization for ITRANS
    try:
        s = w_lower
        s = s.replace("chh", "Ch").replace("ch", "c").replace("w", "v").replace("q", "k")
        s = re.sub(r'ee', 'I', s)
        s = re.sub(r'oo', 'U', s)
        s = re.sub(r'aa', 'A', s)
        if s.endswith("iyan"):
            s = s[:-4] + "iyA.n"
        elif s.endswith("ein"):
            s = s[:-3] + "e.n"
        elif s.endswith("on"):
            s = s[:-2] + "o.n"
        elif len(s) > 2 and s.endswith("a") and s[-2] not in "aeiouAIU":
            s = s[:-1] + "A"
        elif len(s) > 2 and s.endswith("i") and s[-2] not in "aeiouAIU":
            s = s[:-1] + "I"
        dev = sanscript.transliterate(s, sanscript.ITRANS, sanscript.DEVANAGARI)
        # Hindi words almost never end in explicit halant in normal speech/orthography
        if dev.endswith("\u094d"):
            dev = dev[:-1]
        return dev
    except Exception:
        return word

def normalize_script(
    text: str,
    target_script: str = "devanagari",
    preserve_english: bool = True,
    custom_vocab: Optional[List[str]] = None
) -> str:
    """
    Normalizes recognized speech text to the requested script format:
    1. 'devanagari': Pure Hindi script (Devanagari). Converts Romanized Hindi and Urdu to Devanagari.
    2. 'mixed': Code-switched mode: Preserves English words in Latin script while converting Hindi/Urdu to Devanagari.
    3. 'romanized': Preserves or converts to clean Romanized Hindi (never outputs Urdu script).
    """
    if not text or not text.strip():
        return ""

    text = text.strip()

    # Step 1: Detect and eliminate any Urdu / Perso-Arabic unicode characters immediately
    if contains_urdu_arabic(text):
        text = convert_urdu_to_devanagari(text)

    # Step 1b: In pure Devanagari TTS target without preserve_english, expand numbers/codes/acronyms cleanly
    if target_script == "devanagari" and not preserve_english:
        text = expand_hindi_numbers_and_acronyms(text)

    # Step 2: If target is Romanized
    if target_script == "romanized":
        if is_devanagari(text):
            return sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.ITRANS)
        return text

    # Step 3: If text is already mostly Devanagari
    if is_devanagari(text) and not re.search(r'[a-zA-Z]{2,}', text):
        text = re.sub(r'\s*\.\s*', '। ', text)
        text = re.sub(r'([।!?])\1+', r'\1', text)
        return text.strip()

    # Step 4: Code-switched / Romanized text processing
    custom_set = set(w.lower() for w in custom_vocab) if custom_vocab else set()

    # Tokenize preserving punctuation, words, and numbers
    tokens = re.findall(r'[\u0900-\u097F]+|[a-zA-Z]+|[0-9]+|[^\w\s]', text, re.UNICODE)
    result_tokens = []

    for i, token in enumerate(tokens):
        # Punctuation or numbers
        if not token.isalnum() or token.isdigit() or is_devanagari(token):
            if token == '.' and target_script in ("devanagari", "mixed"):
                result_tokens.append('।')
            else:
                result_tokens.append(token)
            continue

        token_lower = token.lower()
        next_tok = tokens[i + 1].lower() if i + 1 < len(tokens) else ""
        prev_tok = tokens[i - 1].lower() if i > 0 else ""

        # Handle ambiguous Hindi/English short words contextually
        if token_lower in AMBIGUOUS_HINDI_ENGLISH and token_lower in HINDI_ROMAN_DICT:
            is_english_ctx = False
            if token_lower == "the" and next_tok and next_tok.isalpha() and is_english_word(next_tok):
                is_english_ctx = True
            elif token_lower == "main" and next_tok and next_tok.isalpha() and is_english_word(next_tok) and next_tok not in HINDI_ROMAN_DICT:
                is_english_ctx = True
            elif token_lower == "in" and prev_tok in ("from", "or", "and", "live", "lives", "stay", "born", "what", "is", "are", "was", "were") and next_tok and is_english_word(next_tok):
                is_english_ctx = True
            elif token_lower in ("to", "is", "he", "are", "us") and (is_english_word(prev_tok) and is_english_word(next_tok)):
                if prev_tok in HINDI_ROMAN_DICT or next_tok in HINDI_ROMAN_DICT:
                    is_english_ctx = False
                else:
                    is_english_ctx = True
            elif token_lower == "do" and prev_tok in ("to", "not", "they", "we", "you"):
                is_english_ctx = True

            if is_english_ctx:
                if preserve_english and target_script == "mixed":
                    result_tokens.append(token)
                else:
                    ipa_dev = english_to_devanagari_ipa(token_lower)
                    result_tokens.append(ipa_dev if ipa_dev else HINDI_ROMAN_DICT[token_lower])
            else:
                result_tokens.append(HINDI_ROMAN_DICT[token_lower])
            continue

        # Strong unambiguous Hindi word -> always Devanagari
        if token_lower in HINDI_ROMAN_DICT and token_lower not in AMBIGUOUS_HINDI_ENGLISH:
            result_tokens.append(HINDI_ROMAN_DICT[token_lower])
            continue

        # Genuine English word or custom vocab -> preserve in mixed mode, IPA-phonetic Devanagari otherwise
        if token_lower in custom_set or is_english_word(token_lower):
            if preserve_english and target_script == "mixed":
                result_tokens.append(token)
            else:
                ipa_dev = english_to_devanagari_ipa(token_lower)
                result_tokens.append(ipa_dev if ipa_dev else transliterate_word_to_devanagari(token_lower))
            continue

        # Fallback: colloquial Hinglish transliteration
        result_tokens.append(transliterate_word_to_devanagari(token_lower))

    # Reconstruct text spacing
    output = ""
    for idx, t in enumerate(result_tokens):
        if idx == 0:
            output += t
        elif t in ('.', ',', '!', '?', ';', ':', '।', '"', "'", ')', ']', '}'):
            output += t
        elif output and output[-1] in ('(', '[', '{', '"', "'"):
            output += t
        else:
            output += " " + t

    return output.strip()
