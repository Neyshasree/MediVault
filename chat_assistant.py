
import re


# ==========================================
# MEDIVAULT OFFLINE CHAT ASSISTANT
# ==========================================

MEDICAL_KNOWLEDGE = {

    "haemoglobin": (
        "Haemoglobin is a protein in red blood cells "
        "that carries oxygen throughout your body."
    ),

    "hemoglobin": (
        "Haemoglobin is a protein in red blood cells "
        "that carries oxygen throughout your body."
    ),

    "glucose": (
        "Glucose is a type of sugar that provides energy "
        "to your body. Blood glucose tests measure the "
        "amount of glucose in your blood."
    ),

    "cholesterol": (
        "Cholesterol is a waxy substance used by your body "
        "to build cells. A lipid profile may measure total "
        "cholesterol, LDL and HDL."
    ),

    "creatinine": (
        "Creatinine is a waste product produced by muscles. "
        "Blood creatinine is one measurement healthcare "
        "professionals use when assessing kidney function."
    ),

    "platelets": (
        "Platelets are blood components that help your "
        "blood clot and prevent excessive bleeding."
    ),

    "white blood cells": (
        "White blood cells are part of your immune system "
        "and help your body fight infections."
    ),

    "red blood cells": (
        "Red blood cells carry oxygen from your lungs "
        "to different parts of your body."
    ),

    "hematocrit": (
        "Hematocrit measures the percentage of your blood "
        "volume made up of red blood cells."
    )
}


GENERAL_HEALTH_KNOWLEDGE = {

    "hydration": (
        "Water helps regulate body temperature, transport "
        "nutrients and support normal body functions. "
        "Drink fluids regularly throughout the day. "
        "Your needs may vary with activity, weather and health."
    ),

    "sleep": (
        "Adequate sleep supports concentration, mood and "
        "general health. Many adults need around 7–9 hours "
        "of sleep each night. A regular sleep schedule "
        "may help improve sleep quality."
    ),

    "fever": (
        "Fever is usually a temporary increase in body "
        "temperature and can occur with infections. Rest "
        "and drink fluids. Seek medical advice if the fever "
        "is persistent, worsening or concerning."
    ),

    "headache": (
        "Headaches can have many causes, including dehydration, "
        "stress, lack of sleep and illness. Rest and hydration "
        "may help. A sudden, extremely severe headache or a "
        "headache with weakness, confusion or vision changes "
        "needs urgent medical assessment."
    ),

    "healthy eating": (
        "A balanced eating pattern can include vegetables, "
        "fruits, whole grains, protein sources and healthy fats. "
        "Try to include a variety of foods and limit excessive "
        "added sugar and highly processed foods."
    ),

    "exercise": (
        "Regular physical activity supports heart health, "
        "muscle strength and general wellbeing. Start at a "
        "comfortable level and increase activity gradually."
    ),

    "stress": (
        "Stress can affect sleep, concentration and mood. "
        "Helpful approaches may include regular breaks, "
        "gentle activity, relaxation exercises and talking "
        "with someone you trust."
    )
}


def normalise_text(text):

    return re.sub(
        r"\s+",
        " ",
        text.lower().strip()
    )


def find_medical_topic(message):

    for term in MEDICAL_KNOWLEDGE:

        if term in message:
            return term

    abbreviations = {
        "rbc": "red blood cells",
        "wbc": "white blood cells",
        "hct": "hematocrit",
        "hb": "haemoglobin",
        "hgb": "haemoglobin",
        "plt": "platelets"
    }

    words = re.findall(r"\b[a-z]+\b", message)

    for word in words:

        if word in abbreviations:
            return abbreviations[word]

    return None


def find_report_result(topic, report_results):

    if not topic or not report_results:
        return None

    for result in report_results:

        test_name = result.get("test", "").lower()

        if topic in test_name or test_name in topic:

            return result

    return None


def generate_health_response(
    user_message,
    report_results=None
):

    message = normalise_text(user_message)

    if not message:
        return "Please type a question so I can help you."

    # Emergency warning
    emergency_keywords = [
        "chest pain",
        "cannot breathe",
        "can't breathe",
        "difficulty breathing",
        "unconscious",
        "severe bleeding",
        "stroke symptoms"
    ]

    if any(word in message for word in emergency_keywords):

        return (
            "Your symptoms may require urgent medical attention. "
            "Please contact your local emergency services or go "
            "to the nearest emergency department now. Do not rely "
            "on this chatbot for emergency assessment."
        )

    # Greetings
    if any(word in message for word in [
        "hello",
        "hi",
        "hey",
        "good morning",
        "good evening"
    ]):

        return (
            "Hello! Welcome to MediVault AI. 💚 "
            "You can ask me about medical terminology, "
            "uploaded report results or general health topics. "
            "What would you like to know?"
        )

    # Thanks
    if any(word in message for word in [
        "thank you",
        "thanks",
        "thank u"
    ]):

        return (
            "You're welcome! 💚 Feel free to ask me "
            "if you have another health-related question."
        )

    # Report-related questions
    if any(word in message for word in [
        "my report",
        "my result",
        "my test",
        "uploaded report",
        "blood test"
    ]):

        topic = find_medical_topic(message)

        result = find_report_result(
            topic,
            report_results
        )

        if result:

            return (
                f"Your saved report contains a result for "
                f"{result['test']}: {result['value']} "
                f"{result.get('unit', '')}. "
                f"The recorded status is "
                f"{result.get('status', 'Not available')}. "
                "This status depends on the reference range "
                "recorded in your report. Please discuss "
                "your result with a healthcare professional."
            )

        return (
            "I can help explain your uploaded medical results. "
            "However, I couldn't identify a matching result "
            "from the information provided to me. Please check "
            "your Medical History page or specify the test name."
        )

    # Medical terminology
    topic = find_medical_topic(message)

    if topic:

        return (
            MEDICAL_KNOWLEDGE[topic]
            + " Would you like to know more about this test?"
        )

    # General health topics
    for keyword, explanation in GENERAL_HEALTH_KNOWLEDGE.items():

        if keyword in message:

            return explanation

    # Unsupported questions
    return (
        "I don't have enough information in my offline "
        "knowledge base to answer that accurately yet. "
        "Try asking about blood tests, haemoglobin, glucose, "
        "cholesterol, hydration, sleep or healthy eating. "
        "For personal medical concerns, please consult "
        "a qualified healthcare professional."
    )
