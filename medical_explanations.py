import re
MEDICAL_EXPLANATIONS = {

    "haemoglobin": {
        "name": "Haemoglobin",
        "explanation": (
            "Haemoglobin is a protein found in red blood cells. "
            "It carries oxygen from your lungs to the rest of your body."
        ),
        "importance": (
            "It helps your body receive the oxygen needed to produce energy."
        )
    },

    "white blood cells": {
        "name": "White Blood Cells",
        "explanation": (
            "White blood cells are part of your immune system. "
            "They help your body fight infections."
        ),
        "importance": (
            "Their levels can change for many reasons, including infections "
            "and inflammation."
        )
    },

    "platelets": {
        "name": "Platelets",
        "explanation": (
            "Platelets are small blood components that help your blood clot "
            "when you have an injury."
        ),
        "importance": (
            "They help prevent excessive bleeding and support wound healing."
        )
    },

    "blood group": {
        "name": "Blood Group",
        "explanation": (
            "Your blood group describes the type of blood you have, "
            "such as A, B, AB or O, along with your Rh factor."
        ),
        "importance": (
            "Blood group information is important when matching blood "
            "for certain medical procedures."
        )
    },

    "glucose": {
        "name": "Blood Glucose",
        "explanation": (
            "Glucose is a type of sugar that provides energy to your body."
        ),
        "importance": (
            "Blood glucose measurements help healthcare professionals "
            "assess blood sugar levels."
        )
    },

    "red blood cells": {
        "name": "Red Blood Cells (RBC)",
        "explanation": (
            "Red blood cells carry oxygen from the lungs "
            "to different parts of the body."
        ),
        "importance": (
            "Their count helps healthcare professionals "
            "assess aspects of blood health."
        )
    },

    "white blood cell count": {
        "name": "White Blood Cell Count (WBC)",
        "explanation": (
            "This measures the number of white blood cells "
            "in a blood sample."
        ),
        "importance": (
            "It can help healthcare professionals assess "
            "immune system activity."
        )
    },

    "hematocrit": {
        "name": "Hematocrit (HCT)",
        "explanation": (
            "Hematocrit measures the percentage of blood "
            "volume made up of red blood cells."
        ),
        "importance": (
            "It provides information about the proportion "
            "of red blood cells in the blood."
        )
    },

    "cholesterol": {
        "name": "Total Cholesterol",
        "explanation": (
            "Cholesterol is a waxy substance found in blood "
            "that the body uses to build cells."
        ),
        "importance": (
            "Cholesterol measurements help healthcare "
            "professionals assess cardiovascular risk."
        )
    },

    "creatinine": {
        "name": "Creatinine",
        "explanation": (
            "Creatinine is a waste product produced by muscles "
            "and filtered from the blood by the kidneys."
        ),
        "importance": (
            "Its blood level is one measurement used to assess "
            "kidney function."
        )
    }

}

def explain_medical_term(term):

    term = term.lower().strip()

    abbreviations = {
        "rbc": "red blood cells",
        "wbc": "white blood cells",
        "hct": "hematocrit",
        "hb": "haemoglobin",
        "hgb": "haemoglobin",
        "plt": "platelets",
        "fbs": "glucose",
        "ldl": "cholesterol",
        "tc": "cholesterol"
    }
    term = abbreviations.get(term, term)

    if term in MEDICAL_EXPLANATIONS:
        return MEDICAL_EXPLANATIONS[term]

    return {
        "name": term.upper(),
        "explanation": (
            "This medical abbreviation or term is not currently "
            "available in the MediVault knowledge base."
        ),
        "importance": (
            "Please consult a healthcare professional for "
            "an accurate explanation."
        )
    }

def detect_medical_results(text):

    patterns = {
        "Haemoglobin": r"ha?emoglobin\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(g/dL)?",
        "White Blood Cells": r"white blood cells?\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(cells/uL|/uL)?",
        "Red Blood Cells": r"red blood cells?\s*(?:\(rbc\))?\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(million/uL|10\^6/uL)?",
        "Hematocrit": r"hematocrit\s*(?:\(hct\))?\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(%)?",
        "Creatinine": r"creatinine\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(mg/dL|umol/L|µmol/L)?",
        "Cholesterol": r"cholesterol\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(mg/dL|mmol/L)?",
        "Glucose": r"glucose\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(mg/dL|mmol/L)?",
        "Platelets": r"platelets?\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(cells/uL|/uL)?"
    }

    results = []
    seen = set()

    for test_name, pattern in patterns.items():

        matches = re.findall(pattern, text, re.IGNORECASE)

        for match in matches:

            value = match[0]
            unit = match[1] or ""

            unique_key = (test_name, value, unit)

            if unique_key not in seen:

                seen.add(unique_key)

                results.append({
                    "test": test_name,
                    "value": value,
                    "unit": unit
                })

    return results


def detect_reference_ranges(text):

    test_labels = {
        "Haemoglobin": r"ha?emoglobin",
        "White Blood Cells": r"white blood cells?",
        "Red Blood Cells": r"red blood cells?",
        "Hematocrit": r"hematocrit",
        "Creatinine": r"creatinine",
        "Cholesterol": r"cholesterol",
        "Glucose": r"glucose",
        "Platelets": r"platelets?"
    }
    results = []

    for test_name, label_pattern in test_labels.items():

        pattern = (
            label_pattern +
            r"\s+(\d+(?:\.\d+)?)"
            r"\s*(?:g/dL|cells/uL|million/uL|mg/dL|%)?"
            r"\s+(\d+(?:\.\d+)?)\s*[-–]\s*"
            r"(\d+(?:\.\d+)?)"
        )

        matches = re.finditer(
            pattern,
            text,
            re.IGNORECASE
        )

        for match in matches:

            results.append({
                "test": test_name,
                "minimum": match.group(2),
                "maximum": match.group(3)
            })

    return results

def compare_medical_results(results, ranges):

    comparisons = []

    for result in results:

        test_name = result["test"]
        value = float(result["value"])

        matching_range = next(
            (item for item in ranges if item["test"] == test_name),
            None
        )

        if matching_range is None:

            status = "Not provided in report"

        else:

            minimum = float(matching_range["minimum"])
            maximum = float(matching_range["maximum"])

            if minimum <= value <= maximum:
                status = "Within range"
            else:
                status = "Outside range"

        comparisons.append({
            "test": test_name,
            "value": result["value"],
            "unit": result["unit"],
            "status": status
        })

    return comparisons