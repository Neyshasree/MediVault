
import re

from medical_explanations import (
    explain_medical_term,
    detect_medical_results,
    compare_medical_results,
    detect_reference_ranges
)


# ==========================================
# TEXT CLEANING
# ==========================================

def clean_text(text):
    return re.sub(r"\s+", " ", str(text).lower()).strip()


# ==========================================
# MEDICAL KNOWLEDGE BASE
# ==========================================

MEDICAL_KNOWLEDGE = {

    "haemoglobin": {
        "keywords": ["haemoglobin", "hemoglobin", "hb", "hgb"],
        "name": "Haemoglobin",
        "explanation": "Haemoglobin is a protein in red blood cells that carries oxygen from the lungs to the rest of the body.",
        "importance": "It helps deliver oxygen to body tissues so they can function properly.",
        "symptoms": "Low haemoglobin may be associated with tiredness, weakness, dizziness, headaches, pale skin and shortness of breath.",
        "causes": "Possible causes include iron deficiency, vitamin B12 or folate deficiency, blood loss and certain medical conditions.",
        "advice": "A blood test and healthcare professional's assessment can help identify the cause. Treatment depends on the underlying reason."
    },

    "red blood cells": {
        "keywords": ["red blood cells", "rbc"],
        "name": "Red Blood Cells",
        "explanation": "Red blood cells carry oxygen from the lungs to different parts of the body using haemoglobin.",
        "importance": "They supply oxygen needed by organs and tissues to work properly.",
        "symptoms": "A low red blood cell count may be associated with tiredness, weakness, dizziness and shortness of breath.",
        "causes": "Possible causes include nutritional deficiencies, blood loss and certain medical conditions.",
        "advice": "A full blood count can help assess red blood cells. Discuss abnormal results with a healthcare professional."
    },

    "white blood cells": {
        "keywords": ["white blood cells", "wbc"],
        "name": "White Blood Cells",
        "explanation": "White blood cells are part of the immune system and help the body fight infections.",
        "importance": "They help identify and respond to harmful germs and other threats.",
        "symptoms": "Abnormal white blood cell levels may not cause obvious symptoms by themselves. Symptoms depend on the underlying cause.",
        "causes": "Levels may change due to infections, inflammation, medicines and other health conditions.",
        "advice": "A full blood count helps assess white blood cells. A healthcare professional should interpret the result."
    },

    "platelets": {
        "keywords": ["platelets", "plt"],
        "name": "Platelets",
        "explanation": "Platelets are small blood components that help blood clot when a blood vessel is injured.",
        "importance": "They help control bleeding and support wound healing.",
        "symptoms": "Low platelet levels may be associated with easy bruising, frequent nosebleeds or unusual bleeding. High levels may not cause symptoms.",
        "causes": "Platelet changes can have several causes, including infections, medicines and certain medical conditions.",
        "advice": "Discuss abnormal platelet results with a healthcare professional, especially if you experience unusual bleeding."
    },

    "glucose": {
        "keywords": ["glucose", "blood sugar", "blood glucose", "fbs"],
        "name": "Blood Glucose",
        "explanation": "Glucose is a type of sugar in the blood and is an important source of energy for the body.",
        "importance": "The body needs to regulate blood glucose to provide energy while maintaining healthy blood sugar levels.",
        "symptoms": "High blood glucose may cause increased thirst, frequent urination, tiredness and blurred vision. Low blood glucose may cause sweating, shaking, hunger and dizziness.",
        "causes": "Blood glucose can be affected by food, physical activity, hormones, medicines and conditions such as diabetes.",
        "advice": "Blood glucose results should be interpreted according to the test type, timing and laboratory reference range."
    },

    "hematocrit": {
        "keywords": ["hematocrit", "haematocrit", "hct"],
        "name": "Haematocrit",
        "explanation": "Haematocrit measures the proportion of blood volume made up of red blood cells.",
        "importance": "It helps healthcare professionals assess red blood cell levels and investigate possible anaemia or other conditions.",
        "symptoms": "Symptoms depend on the reason for an abnormal haematocrit result.",
        "causes": "Low values may be associated with anaemia or blood loss. High values can occur with dehydration and other conditions.",
        "advice": "Haematocrit should be interpreted together with haemoglobin and other blood count results."
    },

    "cholesterol": {
        "keywords": ["cholesterol", "ldl", "hdl", "triglycerides"],
        "name": "Cholesterol",
        "explanation": "Cholesterol is a waxy substance in the blood that the body needs to build cells and produce certain hormones.",
        "importance": "Cholesterol is necessary, but unhealthy levels can increase the risk of cardiovascular disease.",
        "symptoms": "High cholesterol usually does not cause noticeable symptoms. A blood test is needed to measure it.",
        "causes": "Cholesterol levels can be influenced by genetics, diet, physical activity, certain medical conditions and medicines.",
        "advice": "A lipid profile measures different blood fats. Discuss your overall cardiovascular risk and results with a healthcare professional."
    },

    "creatinine": {
        "keywords": ["creatinine"],
        "name": "Creatinine",
        "explanation": "Creatinine is a waste product produced by normal muscle activity. The kidneys filter it from the blood.",
        "importance": "Blood creatinine is used as part of assessing kidney function.",
        "symptoms": "Abnormal creatinine results may not cause symptoms. Symptoms depend on the underlying kidney or other health condition.",
        "causes": "Creatinine can be affected by kidney function, muscle mass, hydration and certain medicines.",
        "advice": "Creatinine is often interpreted together with estimated glomerular filtration rate (eGFR) and other clinical information."
    },

    "blood group": {
        "keywords": ["blood group", "blood type"],
        "name": "Blood Group",
        "explanation": "Blood groups classify blood according to markers on red blood cells. The main ABO groups are A, B, AB and O, with positive or negative Rh status.",
        "importance": "Knowing your blood group is important for safe blood transfusions and certain medical situations.",
        "symptoms": "Blood group is a normal inherited characteristic and does not usually cause symptoms.",
        "causes": "Your blood group is inherited from your biological parents.",
        "advice": "A blood grouping test can identify your ABO and Rh type."
    },

    "anaemia": {
        "keywords": ["anaemia", "anemia"],
        "name": "Anaemia",
        "explanation": "Anaemia is a condition in which the blood has insufficient healthy red blood cells or haemoglobin to carry oxygen adequately.",
        "importance": "It can affect how much oxygen reaches body tissues.",
        "symptoms": "Common symptoms include tiredness, weakness, dizziness, pale skin, headaches and shortness of breath.",
        "causes": "Possible causes include iron deficiency, vitamin B12 or folate deficiency, blood loss and inherited or chronic conditions.",
        "advice": "A healthcare professional can use blood tests to investigate the type and cause of anaemia. Treatment depends on the cause."
    },

    "diabetes": {
        "keywords": ["diabetes", "diabetic"],
        "name": "Diabetes",
        "explanation": "Diabetes is a condition in which blood glucose levels remain too high because the body does not produce enough insulin or cannot use insulin effectively.",
        "importance": "Managing blood glucose helps reduce the risk of long-term complications.",
        "symptoms": "Possible symptoms include increased thirst, frequent urination, tiredness, unexplained weight loss and blurred vision. Some people have no symptoms.",
        "causes": "Different types of diabetes have different causes. Type 1 involves an autoimmune process, while type 2 involves insulin resistance and other factors.",
        "advice": "Diagnosis requires appropriate blood tests. A healthcare professional can recommend a suitable management plan."
    },

    "dehydration": {
        "keywords": ["dehydration", "dehydrated"],
        "name": "Dehydration",
        "explanation": "Dehydration happens when the body loses more fluid than it takes in.",
        "importance": "Water is needed for temperature regulation, circulation and normal body functions.",
        "symptoms": "Possible signs include thirst, dark urine, dry mouth, tiredness and dizziness.",
        "causes": "Causes include insufficient fluid intake, sweating, fever, vomiting and diarrhoea.",
        "advice": "Drink fluids regularly. Severe dehydration, confusion, fainting or inability to keep fluids down needs urgent medical assessment."
    },

    "high blood pressure": {
        "keywords": ["high blood pressure", "hypertension"],
        "name": "High Blood Pressure",
        "explanation": "High blood pressure, also called hypertension, means the force of blood against artery walls is consistently higher than recommended.",
        "importance": "Long-term high blood pressure can increase the risk of heart disease, stroke and kidney problems.",
        "symptoms": "High blood pressure often has no noticeable symptoms, which is why measuring it is important.",
        "causes": "Factors can include genetics, age, diet, inactivity, some medical conditions and certain medicines.",
        "advice": "Regular blood pressure measurements and medical assessment help determine whether treatment is needed."
    },

    "vitamin b12": {
        "keywords": ["vitamin b12", "b12", "cobalamin"],
        "name": "Vitamin B12",
        "explanation": "Vitamin B12 helps the body produce red blood cells and maintain healthy nerve function.",
        "importance": "It is important for blood cell production and the nervous system.",
        "symptoms": "Deficiency may cause tiredness, weakness, numbness, tingling and memory or balance problems.",
        "causes": "Possible causes include low dietary intake, absorption problems and certain medicines or medical conditions.",
        "advice": "A healthcare professional can assess B12 levels and recommend appropriate treatment if needed."
    },

    "iron": {
        "keywords": ["iron deficiency", "iron", "iron levels"],
        "name": "Iron",
        "explanation": "Iron is a mineral needed to make haemoglobin, the protein that carries oxygen in red blood cells.",
        "importance": "Adequate iron helps support oxygen transport and normal energy metabolism.",
        "symptoms": "Iron deficiency may cause tiredness, weakness, dizziness, pale skin and reduced exercise tolerance.",
        "causes": "Possible causes include low dietary intake, blood loss, increased requirements and problems absorbing iron.",
        "advice": "Iron deficiency should be confirmed and its cause investigated. Do not start high-dose iron supplements without appropriate advice."
    }
}


# ==========================================
# MEDICAL TERM AND CONDITION ANSWERS
# ==========================================

def get_medical_term_answer(question):
    question = clean_text(question)

    # Special question: low haemoglobin
    if any(phrase in question for phrase in [
        "low haemoglobin",
        "haemoglobin is low",
        "haemoglobin low",
        "haemoglobin levels are low",
        "haemoglobin level is low",
        "low hemoglobin",
        "hemoglobin is low",
        "hemoglobin low",
        "hemoglobin levels are low",
        "hemoglobin level is low"
    ]):
        return (
            "**What happens when haemoglobin is low?**\n\n"
            "Low haemoglobin means the blood may have a reduced ability "
            "to carry oxygen to body tissues. It can be associated with anaemia.\n\n"
            "**Common symptoms:**\n"
            "- Tiredness and weakness\n"
            "- Dizziness or light-headedness\n"
            "- Shortness of breath\n"
            "- Pale skin\n"
            "- Headaches\n\n"
            "**Possible causes:**\n"
            "- Iron deficiency\n"
            "- Vitamin B12 or folate deficiency\n"
            "- Blood loss\n"
            "- Certain medical conditions\n\n"
            "**What should you do?**\n"
            "A healthcare professional can assess your blood test results "
            "and investigate the cause. Treatment depends on the underlying reason.\n\n"
            "Severe breathlessness, chest pain or fainting needs urgent medical attention."
        )

    # Match a medical topic
    for topic, information in MEDICAL_KNOWLEDGE.items():

        for keyword in information["keywords"]:

            if re.search(r"\b" + re.escape(keyword) + r"\b", question):

                # Symptoms
                if any(word in question for word in [
                    "symptom", "signs", "feel", "feeling"
                ]):
                    return (
                        f"**Symptoms of {information['name']}**\n\n"
                        f"{information['symptoms']}\n\n"
                        "Symptoms alone cannot confirm a condition. "
                        "A medical assessment may be needed."
                    )

                # Causes
                if any(word in question for word in [
                    "cause", "causes", "why does", "why is", "reason"
                ]):
                    return (
                        f"**Possible causes of {information['name']}**\n\n"
                        f"{information['causes']}"
                    )

                # Importance
                if any(word in question for word in [
                    "important", "importance", "function", "purpose", "what does it do"
                ]):
                    return (
                        f"**Why is {information['name']} important?**\n\n"
                        f"{information['importance']}"
                    )

                # Treatment and advice
                if any(word in question for word in [
                    "treatment", "treat", "cure", "what should i do",
                    "how to manage", "management"
                ]):
                    return (
                        f"**Managing {information['name']}**\n\n"
                        f"{information['advice']}"
                    )

                # Food and nutrition questions
                if any(word in question for word in [
                    "food", "foods", "eat", "diet", "nutrition"
                ]) and topic in ["iron", "haemoglobin", "anaemia"]:
                    return (
                        "**Foods that provide iron:**\n\n"
                        "- Lentils and beans\n"
                        "- Chickpeas\n"
                        "- Tofu and tempeh\n"
                        "- Dark green leafy vegetables\n"
                        "- Iron-fortified cereals\n"
                        "- Nuts and seeds\n\n"
                        "Vitamin C foods such as guava, oranges and tomatoes "
                        "can help the body absorb iron from plant foods.\n\n"
                        "Food choices alone may not be enough to treat "
                        "confirmed iron deficiency. Seek medical advice."
                    )

                # General explanation
                return (
                    f"**{information['name']}**\n\n"
                    f"{information['explanation']}\n\n"
                    f"**Why is it important?**\n"
                    f"{information['importance']}\n\n"
                    f"**Common symptoms or related changes:**\n"
                    f"{information['symptoms']}"
                )

    return None


# ==========================================
# GENERAL HEALTH ANSWERS
# ==========================================

def answer_general_health_question(question):
    question = clean_text(question)

    if question in ["hi", "hello", "hey", "good morning", "good evening"]:
        return (
            "Hello! 💚 I'm your MediVault Health Assistant.\n\n"
            "You can ask me about blood tests, medical terms, common health "
            "conditions, symptoms, nutrition and your uploaded reports."
        )

    if any(word in question for word in [
        "what can you do", "help me", "your features", "what do you know"
    ]):
        return (
            "**Welcome to MediVault Health Assistant!**\n\n"
            "I can help with:\n"
            "- Blood components and blood test terminology\n"
            "- Common health conditions\n"
            "- Symptoms and possible causes\n"
            "- Basic nutrition and healthy habits\n"
            "- Understanding supported medical report results\n\n"
            "I provide general information and cannot diagnose diseases "
            "or replace professional medical advice."
        )

    if any(word in question for word in ["fever", "temperature"]):
        return (
            "**Fever**\n\n"
            "Fever is a rise in body temperature that commonly occurs "
            "when the body responds to an infection.\n\n"
            "**What may help:**\n"
            "- Rest and drink enough fluids\n"
            "- Monitor your temperature\n"
            "- Seek medical advice if symptoms persist or worsen\n\n"
            "Seek urgent help for difficulty breathing, confusion, "
            "severe weakness or other serious symptoms."
        )

    if any(word in question for word in ["headache", "head pain"]):
        return (
            "**Headaches**\n\n"
            "Headaches can have several causes, including stress, "
            "dehydration, lack of sleep, illness or migraine.\n\n"
            "Rest and drinking water may help some mild headaches. "
            "Seek urgent medical care for a sudden extremely severe headache, "
            "weakness, confusion or vision or speech difficulties."
        )

    if any(word in question for word in ["hydration", "drink water", "dehydration"]):
        return (
            "**Hydration**\n\n"
            "Water helps regulate body temperature, support digestion "
            "and maintain normal body functions.\n\n"
            "Drink fluids regularly. Your needs may vary with activity, "
            "weather and health conditions."
        )

    if any(word in question for word in ["sleep", "insomnia"]):
        return (
            "**Healthy Sleep**\n\n"
            "Good sleep supports physical health, memory, concentration "
            "and emotional wellbeing.\n\n"
            "A regular sleep schedule, comfortable sleeping environment "
            "and limiting caffeine late in the day may help."
        )

    if any(word in question for word in [
        "exercise", "physical activity", "workout"
    ]):
        return (
            "**Physical Activity**\n\n"
            "Regular physical activity supports heart health, muscle strength "
            "and general wellbeing.\n\n"
            "Start at a comfortable level and increase activity gradually. "
            "Choose activities that suit your fitness and health."
        )

    if any(word in question for word in [
        "balanced diet", "healthy food", "nutrition", "healthy eating"
    ]):
        return (
            "**Balanced Nutrition**\n\n"
            "A balanced diet generally includes:\n"
            "- Vegetables and fruits\n"
            "- Whole grains\n"
            "- Protein sources such as beans, lentils, tofu, eggs or fish\n"
            "- Healthy fats\n\n"
            "Nutritional needs vary between individuals."
        )

    if any(word in question for word in ["stress", "anxiety"]):
        return (
            "**Stress and Wellbeing**\n\n"
            "Stress is the body's response to challenging situations. "
            "It can affect sleep, concentration and mood.\n\n"
            "Regular rest, physical activity, relaxation techniques "
            "and support from trusted people may help. Seek professional "
            "support if stress or anxiety is affecting daily life."
        )

    if any(word in question for word in ["thank you", "thanks"]):
        return "You're welcome! 💚 Feel free to ask another health question."

    return (
        "I'm still learning about this topic in my local medical knowledge base.\n\n"
        "I can currently explain common blood tests, selected health conditions, "
        "symptoms, nutrition, hydration, sleep and exercise.\n\n"
        "For personal medical concerns, please consult a healthcare professional."
    )


# ==========================================
# MEDICAL REPORT ANSWERS
# ==========================================

def answer_report_question(question, extracted_text):

    if not extracted_text or not extracted_text.strip():
        return (
            "I couldn't find readable text in this report. "
            "Please check whether the document was extracted successfully."
        )

    results = detect_medical_results(extracted_text)
    ranges = detect_reference_ranges(extracted_text)
    comparisons = compare_medical_results(results, ranges)

    question = clean_text(question)

    if any(word in question for word in [
        "all results", "show results", "test results", "my results"
    ]):

        if not comparisons:
            return "I couldn't identify supported blood test results in this report."

        response = "**Results found in your report:**\n\n"

        for item in comparisons:
            response += (
                f"• {item['test']}: {item['value']} {item['unit']} "
                f"— {item['status']}\n"
            )

        response += (
            "\nThese are automated comparisons based on reference ranges "
            "detected in the document. They are not a diagnosis."
        )

        return response

    term_answer = get_medical_term_answer(question)

    if term_answer:
        return term_answer

    if comparisons:

        response = "**I found these results in your uploaded report:**\n\n"

        for item in comparisons:
            response += (
                f"• {item['test']}: {item['value']} {item['unit']} "
                f"— {item['status']}\n"
            )

        response += "\nYou can ask me about a specific result."

        return response

    return (
        "I couldn't find a matching result for your question in this report. "
        "Please check the extracted report text or consult your healthcare professional."
    )


# ==========================================
# FOLLOW-UP QUESTION SUPPORT
# ==========================================

def find_previous_topic(conversation_history):

    if not conversation_history:
        return None

    for item in reversed(conversation_history):

        role = item[0]
        message = clean_text(item[1])

        if role != "user":
            continue

        for topic, information in MEDICAL_KNOWLEDGE.items():

            for keyword in information["keywords"]:

                if re.search(r"\b" + re.escape(keyword) + r"\b", message):
                    return topic

    return None


# ==========================================
# MAIN AI RESPONSE FUNCTION
# ==========================================

def generate_ai_response(
    question,
    extracted_text=None,
    conversation_history=None
):

    if not question or not question.strip():
        return "Please enter a question so I can help you."

    question = question.strip()
    clean_question = clean_text(question)

    # Check follow-up questions
    follow_up_phrases = [
        "why is it important",
        "why is that important",
        "what is its function",
        "what does it do",
        "tell me more",
        "explain more",
        "what about its function",
        "what are its benefits",
        "why does it matter",
        "what are the symptoms",
        "what causes it",
        "what are its causes",
        "how can i improve it",
        "how can it be treated"
    ]

    is_follow_up = any(
        phrase in clean_question for phrase in follow_up_phrases
    )

    if is_follow_up:

        previous_topic = find_previous_topic(conversation_history)

        if previous_topic:

            information = MEDICAL_KNOWLEDGE[previous_topic]

            if any(word in clean_question for word in [
                "symptom", "signs"
            ]):
                return (
                    f"**Symptoms of {information['name']}**\n\n"
                    f"{information['symptoms']}"
                )

            if any(word in clean_question for word in [
                "cause", "causes"
            ]):
                return (
                    f"**Possible causes of {information['name']}**\n\n"
                    f"{information['causes']}"
                )

            if any(word in clean_question for word in [
                "improve", "treated", "treatment"
            ]):
                return (
                    f"**Managing {information['name']}**\n\n"
                    f"{information['advice']}"
                )

            return (
                f"We were discussing **{information['name']}**.\n\n"
                f"**Why is it important?**\n"
                f"{information['importance']}\n\n"
                f"**Explanation:**\n"
                f"{information['explanation']}"
            )

    # Check whether the question refers to an uploaded report
    if extracted_text:

        report_keywords = [
            "my report",
            "uploaded report",
            "blood test",
            "my results",
            "this report",
            "in my report",
            "according to my report"
        ]

        if any(keyword in clean_question for keyword in report_keywords):
            return answer_report_question(question, extracted_text)

    # Search the medical knowledge base
    term_answer = get_medical_term_answer(question)

    if term_answer:
        return term_answer

    # Search general health topics
    return answer_general_health_question(question)
